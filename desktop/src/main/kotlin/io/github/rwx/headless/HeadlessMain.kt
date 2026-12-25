package io.github.rwx.headless

import com.corrodinggames.rts.gameFramework.GameEngine
import com.corrodinggames.rts.gameFramework.MusicManager
import com.corrodinggames.rts.gameFramework.NullMusicFactory
import com.corrodinggames.rts.game.ai.custom.rwx_cli_tool.RwxCliTool
import io.github.rwx.*
import io.github.rwx.app.*
import io.github.rwx.di.coreModule
import io.github.rwx.di.desktopModule
import io.github.rwx.ui.di.uiModule
import io.github.rwx.i18n.LocaleSettings
import io.github.rwx.geometry.Viewport
import org.koin.core.context.GlobalContext
import org.koin.dsl.module
import java.util.concurrent.CountDownLatch
import javax.swing.SwingUtilities

object HeadlessMain {
    fun run(options: AppOptions) {
        System.setProperty("java.awt.headless", "true")
        RwxCliTool.forceUtf8Stdio()
        configureDesktopLogging()
        GameEngine.isHeadlessMode = true
        GameEngine.isMenuBackgroundDisabled = true
        GameEngine.isNonAndroidVersion = true
        GameEngine.isDesktopInitialized = true
        GameEngine.isJavaDesktopVersion = true
        // Keep the same PC protocol and simulation rules as GUI clients.
        GameEngine.isPCOrIOSVersion = true
        MusicManager.musicFactory = NullMusicFactory()
        GlobalContext.startKoin { modules(coreModule, uiModule, desktopModule, module { single { options } }) }
        val koin = GlobalContext.get()
        koin.get<PlatformStorage>().createDirectories()
        LocaleSettings.initialize()
        val game = koin.get<HeadlessAppSession>()
        val viewport = Viewport(1280, 720)
        val done = CountDownLatch(1)
        var cli: RwxCliTool? = null
        var app: AppSession? = null
        SwingUtilities.invokeAndWait {
            game.preload(viewport)
            app = installApp(
                viewportProvider = { viewport },
                scheduler = SwingFrameScheduler(framePump = {
                    try { game.pump() } catch (error: Throwable) {
                        val microExit = com.corrodinggames.rts.game.ai.custom.micro.MicroRuntime.failed(error)
                        logger.error(error) { "Headless simulation failed" }
                        // A micro case exits from its own thread: this frame still holds the
                        // GameLogic monitor that the shutdown hook needs to disconnect networking.
                        if (!microExit) kotlin.system.exitProcess(1)
                    }
                }),
                presenter = GameFramePresenter { },
                options = options,
                onQuit = { cli?.close(); app?.close(); done.countDown() },
            )
            cli = RwxCliTool.start(
                { command, arguments -> app!!.executeCliCommand(command, arguments).join() },
                false,
                app!!.cliDelivery,
            )
            println("RWX_HEADLESS_READY pid=${ProcessHandle.current().pid()} renderer=none audio=none")
        }
        Runtime.getRuntime().addShutdownHook(Thread {
            cli?.close()
            GameEngine.getInstance()?.networkEngine?.disconnectNetworking("process exiting")
        })
        done.await()
        GlobalContext.stopKoin()
        kotlin.system.exitProcess(0)
    }
}
