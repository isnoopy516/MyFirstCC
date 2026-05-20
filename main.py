# -*- coding: utf-8 -*-
"""
番茄钟桌面应用 - 主入口模块

================================ 架构概览 ================================

    本模块是整个应用的"组装工厂"。它负责：
    1. 创建所有核心组件（计时引擎、UI 窗口、系统托盘、通知管理器）
    2. 通过回调函数和消息队列将所有组件串联成一个完整的工作流
    3. 启动 tkinter 主事件循环，开始响应用户交互

    ┌─────────────────────────────────────────────────────────────────┐
    │                        数据流向                                  │
    │                                                                 │
    │   用户点击按钮 ──→ TimerEngine (后台线程)                        │
    │                         │                                       │
    │                    queue.Queue                                   │
    │                         │                                       │
    │                         ↓                                       │
    │              MainWindow._poll_queue()                            │
    │              (每 100ms 轮询一次)                                 │
    │                         │                                       │
    │              ┌──────────┼──────────┐                             │
    │              ↓          ↓          ↓                             │
    │         TimerDisplay  ControlPanel  TrayManager                  │
    │         (倒计时+圆弧) (按钮状态)   (托盘图标+菜单)               │
    │                                                                 │
    │   计时结束 → NotificationManager → 弹窗 + 声音 + 气泡            │
    └─────────────────────────────────────────────────────────────────┘

=============================== 状态机说明 ===============================

    计时引擎内部状态流转（由 timer_engine.TimerEngine 管理）：

        IDLE ──[用户点开始]──→ WORKING (25分钟专注)
                                   │
                             [计时自然结束]
                                   │
                       session < 4? ─── 是 ──→ SHORT_BREAK (5分钟)
                             │                      │
                             否                [计时自然结束]
                             │                      │
                             ↓                      ↓
                       LONG_BREAK (15分钟)    WORKING (下一轮)
                             │
                       [计时自然结束]
                             │
                             ↓
                          IDLE (等待用户开始新循环)

        任意状态 ──[用户点暂停]──→ PAUSED
        PAUSED    ──[用户点继续]──→ 恢复之前的状态
        任意状态 ──[用户点重置]──→ IDLE

========================================================================
"""

import ctypes       # 调用 Windows API 设置 DPI 感知，让高分辨率屏幕上字体不模糊
import queue        # 线程安全队列：计时线程 → UI 主线程 的唯一通信通道
import sys          # sys.exit() 彻底退出进程


# ─── 导入计时引擎（纯逻辑，不依赖 tkinter） ───
from timer_engine import TimerEngine, IDLE, WORKING, SHORT_BREAK, LONG_BREAK, PAUSED

# ─── 导入 UI 层组件 ───
from ui.main_window import MainWindow          # 主窗口：承载所有界面的容器
from ui.control_panel import ControlPanel      # 控制面板：开始/暂停/重置 按钮
from ui.session_tracker import SessionTracker  # 会话追踪器：显示当前完成了几轮番茄

# ─── 导入系统托盘和通知模块 ───
from tray_manager import TrayManager                  # 系统托盘：最小化到托盘、右键菜单
from notification_manager import NotificationManager  # 通知管理：弹窗、气泡、系统提示音


# ============================================================================
#  main() —— 应用程序入口
# ============================================================================
def main():
    """
    组装并启动番茄钟应用。

    按以下顺序完成初始化：
    1. 设置 Windows DPI 感知（保证高清屏显示清晰）
    2. 创建消息队列（计时线程和 UI 线程之间的唯一通信通道）
    3. 创建计时引擎（纯逻辑，不涉及 UI）
    4. 创建系统托盘管理器（右键菜单、最小化到托盘）
    5. 创建主窗口（tkinter 根窗口，含倒计时显示、按钮、会话点）
    6. 创建通知管理器（计时结束时的弹窗 + 声音）
    7. 将以上所有组件通过回调函数串联起来
    8. 启动系统托盘图标，进入 tkinter 主事件循环
    """

    # ------------------------------------------------------------------
    # 1. Windows DPI 感知设置
    #    告诉 Windows 本程序自己处理 DPI 缩放，而不是让系统强制拉伸。
    #    如果不设置，在 4K / 150% 缩放的屏幕上整个窗口会变得模糊。
    # ------------------------------------------------------------------
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass  # 非 Windows 系统或无权限时静默忽略

    # ------------------------------------------------------------------
    # 2. 创建线程安全的消息队列
    #    这是计时引擎（后台线程）与 UI 主线程之间唯一的通信通道。
    #
    #    设计原则：
    #    - tkinter 不是线程安全的，任何 UI 操作都必须在主线程执行
    #    - 计时引擎运行在自己独立的 daemon 线程中
    #    - 引擎只向队列写入消息，从不直接触碰 tkinter 对象
    #    - UI 通过 root.after() 定时轮询队列，在主线程中消费消息
    #
    #    消息格式（统一为二元组）：
    #    ("tick",  {"remaining": <int>, "total": <int>, "state": <str>, "session": <int>})
    #    ("state", {"state": <str>, "remaining": <int>, "total": <int>, "session": <int>})
    #    ("end",   {"state": <str>, "session": <int>})
    #    ("reset", {"session": <int>})
    # ------------------------------------------------------------------
    msg_queue = queue.Queue()

    # ------------------------------------------------------------------
    # 3. 创建计时引擎
    #    TimerEngine 本身不依赖任何 UI 框架，可以独立测试。
    #    它通过 msg_queue 向外部报告自己的状态变化和倒计时变化。
    # ------------------------------------------------------------------
    engine = TimerEngine(msg_queue)

    # ==================================================================
    #  以下用闭包 (closure) 定义了一组回调函数。
    #  这些函数被托盘菜单和按钮组件引用，但它们需要访问 engine、
    #  window、tray 等在这里定义的局部变量，所以必须嵌套在 main() 内。
    #
    #  优点：所有组件之间的 wiring（连接关系）集中在一处，一目了然。
    #  代价：这些函数只能在 main() 内部被引用，无法在外部单独测试。
    # ==================================================================

    # ──── 托盘管理器占位符 ────
    # tray 变量先设为 None，等 TrayManager 构造完成后再赋值。
    # 这么做是因为 TrayManager 的构造参数（on_show, on_pause 等）
    # 需要引用这个 tray 变量本身（用于 update_state 更新菜单文字）。
    tray = None

    # ──── 托盘回调：显示窗口 ────
    def on_tray_show():
        """右键托盘菜单 → 'Show'：从托盘恢复窗口到前台"""
        root = window.get_root()
        root.deiconify()       # 取消隐藏（withdraw 的反操作）
        root.lift()            # 提升窗口到所有窗口之上
        root.focus_force()     # 强制夺取键盘焦点

    # ──── 托盘回调：暂停 ────
    def on_tray_pause():
        """右键托盘菜单 → 'Pause'：暂停当前计时"""
        engine.pause()                                    # 暂停引擎（线程挂起）
        tray.update_state(engine.get_state())             # 刷新托盘菜单文字（Pause → Resume）

    # ──── 托盘回调：继续 ────
    def on_tray_resume():
        """右键托盘菜单 → 'Resume'：恢复暂停的计时"""
        engine.resume()                                   # 恢复引擎（线程继续）
        tray.update_state(engine.get_state())             # 刷新托盘菜单文字（Resume → Pause）

    # ──── 托盘回调：重置 ────
    def on_tray_reset():
        """右键托盘菜单 → 'Reset'：重置计时器到初始状态"""
        engine.reset()             # 停止计时线程，状态回到 IDLE，会话计数归零
        tray.update_state(IDLE)  # 托盘菜单恢复初始状态

    # ──── 托盘回调：退出 ────
    def on_tray_quit():
        """右键托盘菜单 → 'Quit'：完全退出应用"""
        engine.reset()      # 停止计时线程，释放资源
        tray.stop()         # 移除系统托盘图标
        window.destroy()    # 销毁 tkinter 窗口
        sys.exit(0)         # 确保进程彻底退出（包括所有 daemon 线程）

    # ------------------------------------------------------------------
    # 4. 正式创建系统托盘管理器
    #    参数是上面定义的 5 个回调函数。
    #    托盘图标为一个红色番茄，32x32 像素。
    # ------------------------------------------------------------------
    tray = TrayManager(
        on_show=on_tray_show,
        on_pause=on_tray_pause,
        on_resume=on_tray_resume,
        on_reset=on_tray_reset,
        on_quit=on_tray_quit,
    )

    # ──── 窗口最小化到托盘的回调 ────
    def on_minimize_to_tray():
        """
        用户点击窗口右上角 × 按钮时触发。
        我们不关闭窗口，而是隐藏它（托盘图标依然存在）。
        唯一的退出方式是右键托盘菜单 → Quit。
        """
        window.get_root().withdraw()  # 隐藏窗口，但不销毁；托盘图标保持运行

    # ------------------------------------------------------------------
    # 5. 创建主窗口
    #    - 初始化 tkinter.Tk 作为根窗口
    #    - 创建倒计时显示区（Canvas 圆弧 + MM:SS 数字）
    #    - 占位控制面板和会话追踪器（稍后通过 set_components 装入）
    #    - 启动 100ms 间隔的队列轮询定时器
    # ------------------------------------------------------------------
    window = MainWindow(engine, on_minimize_to_tray=on_minimize_to_tray)

    # ------------------------------------------------------------------
    # 6. 创建通知管理器
    #    负责计时结束时的三层提醒：
    #    ① 系统提示音（winsound.MessageBeep）
    #    ② 托盘气泡（tray.notify）
    #    ③ 弹窗对话框（tkinter.messagebox.showinfo）
    # ------------------------------------------------------------------
    notifier = NotificationManager(window.get_root(), tray)

    # ──── 控制面板回调：开始/暂停/继续 ────
    def on_start_pause():
        """
        根据当前引擎状态执行不同的动作：
        - IDLE          → 开始新计时（初次启动或长休息结束后）
        - WORKING/BREAK → 暂停当前计时
        - PAUSED        → 恢复被暂停的计时

        动作完成后同步更新托盘菜单文字（Pause ↔ Resume）。
        """
        state = engine.get_state()
        if state == IDLE:
            # 空闲状态：启动计时
            # start() 会自动判断进入 WORKING 还是 LONG_BREAK
            engine.start()
            tray.update_state(engine.get_state())
        elif state in (WORKING, SHORT_BREAK, LONG_BREAK):
            # 正在运行：暂停计时
            # pause() 会记录暂停时间点，确保恢复后续时准确
            engine.pause()
            tray.update_state(PAUSED)  # 托盘菜单变为 Resume
        elif state == PAUSED:
            # 已暂停：恢复计时
            # resume() 会计算暂停时长并补偿，保证总时长不变
            engine.resume()
            tray.update_state(engine.get_state())

    # ──── 控制面板回调：重置 ────
    def on_reset():
        """重置计时器：停止当前计时、会话计数归零、回到初始 25:00"""
        engine.reset()
        tray.update_state(IDLE)

    # ------------------------------------------------------------------
    # 7. 创建控制面板和会话追踪器
    #    控制面板：Start/Pause 按钮 + Reset 按钮，按钮文字随状态变化
    #    会话追踪器：一排 4 个圆点，完成的番茄用实心圆点表示
    # ------------------------------------------------------------------
    control_panel = ControlPanel(window.get_root(), on_start_pause, on_reset)
    session_tracker = SessionTracker(window.get_root())

    # ------------------------------------------------------------------
    # 8. 将子组件注入主窗口
    #    主窗口在构造时已经搭好了骨架（倒计时显示区），
    #    现在把控制面板和会话追踪器装进去，组成完整界面。
    #    同时注入托盘管理器和通知管理器，让主窗口能在
    #    收到队列消息时更新托盘提示文字、在计时结束时触发通知。
    # ------------------------------------------------------------------
    window.set_components(control_panel, session_tracker)
    window.set_tray_manager(tray)
    window.set_notification_manager(notifier)

    # ==================================================================
    #  9. 扩展主窗口的消息处理逻辑（Monkey Patch）
    #
    #     MainWindow._handle_message() 原本只处理 UI 层关心的逻辑：
    #    更新倒计时数字、圆弧进度、会话圆点。
    #
    #     这里通过替换实例方法，额外注入对 control_panel 和 tray 的
    #    状态同步逻辑。这样当引擎状态变化时，按钮文字和托盘菜单
    #    都会自动跟着刷新。
    #
    #     为什么不用继承？因为 MainWindow 不应该知道 ControlPanel
    #     和 TrayManager 的存在——那是 main.py 的职责。用闭包 +
    #     方法替换，保持了各模块之间的低耦合。
    # ==================================================================

    original_handle = window._handle_message  # 保存原始方法，稍后在包装器内调用

    def new_handle_message(msg):
        """
        包装后的消息处理器。
        在原始 UI 更新逻辑之前，先根据消息类型同步控制面板和托盘状态。

        msg 格式：("kind", data_dict)
        由 timer_engine.TimerEngine 的计时线程写入队列。
        """
        kind, data = msg

        if kind == "state":
            # 引擎状态变化（IDLE → WORKING、WORKING → SHORT_BREAK 等）
            # 同步：按钮文字（Start/Pause/Resume）+ 托盘菜单文字
            state = data["state"]
            control_panel.update_for_state(state)
            tray.update_state(state)

        elif kind == "end":
            # 计时自然结束。
            # 此时引擎已经自动进入下一阶段（见 _advance 逻辑），
            # 所以用 engine.get_state() 获取新状态再同步。
            # 注意：此时 MainWindow._on_end() 也会触发弹窗通知。
            control_panel.update_for_state(engine.get_state())
            tray.update_state(engine.get_state())

        elif kind == "reset":
            # 手动重置。所有 UI 回到初始状态。
            control_panel.update_for_state(IDLE)
            tray.update_state(IDLE)

        # 无论如何，执行原始的消息处理逻辑：
        # tick → 更新倒计时数字和圆弧进度
        # state → 更新界面配色和会话圆点
        # end → 触发通知弹窗
        # reset → 重置倒计时显示到 25:00
        original_handle(msg)

    # 将实例方法替换为包装后的闭包函数
    # Python 会先在实例的 __dict__ 中查找，找到后直接调用（不会自动传 self）
    window._handle_message = new_handle_message

    # ==================================================================
    #  10. 启动应用
    #
    #      tray.start() 会在独立的 daemon 线程中启动托盘图标和消息循环。
    #      它与 tkinter 的 mainloop() 并存，互不干扰。
    #
    #      root.mainloop() 会阻塞当前线程，进入 tkinter 事件循环。
    #      此后所有交互（点击按钮、关闭窗口、托盘菜单）都通过回调函数驱动。
    # ==================================================================
    tray.start()
    window.get_root().mainloop()


# ============================================================================
#  Python 标准入口：脚本直接运行时执行 main()
# ============================================================================
if __name__ == "__main__":
    main()
