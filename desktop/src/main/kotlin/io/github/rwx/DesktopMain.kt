package io.github.rwx

import com.corrodinggames.rts.gameFramework.GameEngine
import com.corrodinggames.rts.gameFramework.InputController
import com.corrodinggames.rts.gameFramework.SettingsEngine
import io.github.rwx.app.AppOptions
import io.github.rwx.app.GameFramePresenter
import io.github.rwx.app.installApp
import com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliTool
import io.github.rwx.di.coreModule
import io.github.rwx.di.desktopModule
import io.github.rwx.i18n.LocaleSettings
import io.github.rwx.headless.HeadlessDesktopRunner
import io.github.rwx.render.canvas.GameFontMetrics
import io.github.rwx.settings.GameSettingsRepository
import io.github.rwx.skia.SkiaGameSession
import io.github.rwx.skia.SkiaGameView
import io.github.rwx.slick.SlickFramePresenter
import io.github.rwx.slick.SlickGameSession
import io.github.rwx.steam.SteamBridge
import io.github.rwx.ui.AppUiState
import io.github.rwx.ui.ColorSchemeRegistry
import io.github.rwx.ui.host.LoadingSceneHost
import io.github.rwx.ui.model.SettingsModel
import org.koin.core.component.KoinComponent
import org.koin.core.component.get
import org.koin.core.context.GlobalContext
import org.koin.dsl.module
import javax.swing.SwingUtilities
import java.util.concurrent.atomic.AtomicReference

object DesktopMain : KoinComponent {
    @JvmStatic
    fun main(args: Array<String>) {
        val loopDir = args.firstOrNull { it.startsWith("--rollout-loop=") }?.substringAfter('=')?.takeIf { it.isNotBlank() }
        val effectiveArgs = if (loopDir == null) args else args.filterNot { it.startsWith("--rollout-loop=") }.toTypedArray()
        val startup = AppOptions.parseArgs(effectiveArgs, isDesktop = true)
        startup.dataDir?.let { System.setProperty("launch.dir", java.io.File(it).absolutePath) }
        startup.cliPortFile?.let { System.setProperty("rwx.cli.portFile", java.io.File(it).absolutePath) }
        if (loopDir != null) {
            io.github.rwx.headless.rollout.RolloutLoop.run(loopDir, startup)
            return
        }
        if (startup.rolloutConfig != null || startup.replayCheck != null) {
            // A rollout owns the whole process: one fully configured AI-vs-AI match (or one replay
            // verification pass), as fast as the CPU allows, then exit. No app, CLI or renderer.
            io.github.rwx.headless.rollout.HeadlessRollout.run(startup)
            return
        }
        if (startup.headless) {
            // --headless covers two different jobs. The batch runner loads exactly one map,
            // replay or server, steps a fixed number of frames and exits; it needs no app layer.
            // Everything else (CLI, alert delivery, evaluation, micro cases) needs the full app
            // loop, so it goes through HeadlessMain. --map/--ticks are the only batch-only flags,
            // which makes them the unambiguous signal for the first job.
            if (startup.headlessMapPath != null || startup.headlessTickLimit != null) {
                configureDesktopLogging()
                val exitCode = try {
                    io.github.rwx.headless.HeadlessDesktopRunner.run(startup)
                    0
                } catch (error: Throwable) {
                    error.printStackTrace()
                    1
                }
                kotlin.system.exitProcess(exitCode)
            }
            io.github.rwx.headless.HeadlessMain.run(startup)
            return
        }
        if (startup.window) {
            // Explicit "I want to watch this run": the GUI is already the default without
            // --headless, but scripts and docs should say so out loud.
            println("RWX_WINDOW enabled renderer=gui case=${startup.evaluateCase ?: startup.microConfig ?: "-"}")
        }
        // CLI 模式下先把标准输出切到 UTF-8：Windows 默认按 GBK 写日志，Python 等客户端
        // 按 UTF-8 读取时中文会乱码；必须早于日志系统初始化。
        if (args.any { it == "--rwx-cli" }) RwxCliTool.forceUtf8Stdio()
        configureDesktopLogging()
        val options = AppOptions.parseArgs(args, isDesktop = true)
        configureLwjglMemoryStack()
        System.setProperty("org.lwjgl.opengl.contextAPI", "native")
        GameEngine.isMenuBackgroundDisabled = true
        GameEngine.isNonAndroidVersion = true
        GameEngine.isDesktopInitialized = true
        GameEngine.isJavaDesktopVersion = true
        GameEngine.isPCOrIOSVersion = true
        InputController.b = DesktopInputHandler()
        ensureDesktopOpenAlMusicFactory()
        GlobalContext.startKoin { modules(coreModule, desktopModule, module { single { options } }) }
        val storedBackendId =
            get<PreferenceStorage>().preference(PREFERENCE_NAME).getString("desktopRenderBackend", "slick")
        val renderBackend = DesktopRenderBackend.selectedId(options.backendId, storedBackendId)
        (get<CrashReporter>() as? FileCrashReporter)?.installAsDefaultUncaughtExceptionHandler()
        GameFontMetrics.install(DesktopFontMetrics(get<PlatformStorage>()))
        SettingsEngine.getInstance().save()
        val settings = SettingsModel().also {
            get<GameSettingsRepository>().loadInto(it)
            get<GameSettingsRepository>().saveFrom(it)
        }
        LocaleSettings.initialize()
        if (options.colorSchemeId != ColorSchemeRegistry.defaultSchemeId) {
            settings.selectedColorSchemeId.value = options.colorSchemeId
        }
        val bridge = get<PlatformBridge>()
        val steamBridge = SteamBridge()
        if (steamBridge.init(options.noSteam)) {
            GameEngine.isSteamModeEnabled = true
            logger.info { "Steam initialized; playtime and overlay enabled" }
        } else {
            logger.info { "Steam unavailable; running without Steam features" }
        }
        Runtime.getRuntime().addShutdownHook(Thread { steamBridge.shutdown() })
        SwingUtilities.invokeLater {
            val cliTool = AtomicReference<RwxCliTool?>(null)
            val cuaMode = AtomicReference<AutoCloseable?>(null)
            val host = when (renderBackend) {
                DesktopRenderBackend.Skia -> SwingAppHost.create(
                    fullscreen = SettingsEngine.getInstance().slick2dFullScreen,
                    shutdownRenderer = { get<SkiaGameSession>().close() },
                    skiaGameContent = { inputEnabled ->
                        SkiaGameView(session = get<SkiaGameSession>(), inputEnabled = inputEnabled)
                    },
                )

                DesktopRenderBackend.Slick -> SwingAppHost.create(
                    fullscreen = SettingsEngine.getInstance().slick2dFullScreen,
                    // CUA 客户区尺寸在建窗前就定下来：pack() 会把它加上装饰，避免窗口显示后再改尺寸
                    // （GL 画布正在加载地图时被 resize 会把加载握手打乱，界面会卡在 Loading map data）。
                    preferredClientSize = options.cuaConfig?.let(io.github.rwx.cua.CuaWindow::preferredSize),
                )
                DesktopRenderBackend.Headless -> error("Headless mode does not create a desktop host")
            }
            bridge.filePickerHost = host
            com.corrodinggames.rts.game.ai.custom.rwx_cua.RwxCuaCollection.installDesktopClose(host::requestClose)
            if (options.cuaConfig != null && java.lang.Boolean.getBoolean("rwx.cua.collectOnStart")) {
                com.corrodinggames.rts.game.ai.custom.rwx_cua.RwxCuaCollection.armOnDesktopLaunch()
            }
            host.closeCompletion.whenComplete { _, error ->
                if (error != null) {
                    logger.error(error) { "Desktop shutdown failed; native frame was not disposed" }
                } else {
                    com.corrodinggames.rts.game.ai.custom.rwx_cua.RwxCuaCollection.windowClosed()
                    cliTool.getAndSet(null)?.close()
                    cuaMode.getAndSet(null)?.close()
                    bridge.filePickerHost = null
                    GlobalContext.stopKoin()
                    kotlin.system.exitProcess(0)
                }
            }
            host.installComposeStartupUi(AppUiState(
                composeEnabled = true,
                colorSchemeId = settings.selectedColorSchemeId.value,
                overlayOpacity = settings.overlayOpacity.value,
                loading = LoadingSceneHost(settings).snapshot(),
            ))
            try {
                val presenter: GameFramePresenter = when (renderBackend) {
                    DesktopRenderBackend.Skia -> GameFramePresenter { }
                    DesktopRenderBackend.Slick -> SlickFramePresenter { host.presentSnapshot(get<SlickGameSession>().currentSnapshot()) }
                    DesktopRenderBackend.Headless -> error("Headless mode does not create a frame presenter")
                }
                val session = installApp(
                    viewportProvider = { host.viewport },
                    scheduler = SwingFrameScheduler(framePump = steamBridge::pump),
                    presenter = presenter,
                    options = options,
                    onQuit = host::requestClose,
                )
                host.installComposeUi(session)
                if (options.rwxCliEnabled) {
                    cliTool.set(RwxCliTool.start(
                        { command, arguments -> session.executeCliCommand(command, arguments).get() },
                        session.cliDelivery,
                    ))
                }
                if (options.cuaConfig != null) {
                    require(renderBackend == DesktopRenderBackend.Slick) { "--cua needs the slick renderer" }
                    cuaMode.set(io.github.rwx.cua.CuaWindow.install(options, host))
                }
            } catch (error: Throwable) {
                bridge.filePickerHost = null
                host.dispose()
                throw error
            }
        }
    }
}
