package io.github.rwx.app

import com.corrodinggames.rts.game.GameLogic
import com.corrodinggames.rts.gameFramework.GameEngine
import com.corrodinggames.rts.game.ai.strategy.AiDefinition
import com.corrodinggames.rts.game.ai.strategy.AiRegistry
import com.corrodinggames.rts.game.ai.strategy.AiStrategy
import com.corrodinggames.rts.gameFramework.network.GameRoomSettings
import io.github.rwx.session.BattleRoomPlayerSnapshot
import io.github.rwx.ui.model.DialogFormField
import kotlin.test.*

class RwxRoomAiChoicesTest {
    @BeforeTest
    fun setUp() {
        if (GameEngine.getInstance() == null) GameLogic()
    }

    @Test
    fun `new registration automatically appears in room UI`() {
        val testCode = 1000
        AiRegistry.register(AiDefinition.custom(testCode, "test.ai", "Test AI", "测试AI") {
            object : AiStrategy { override fun id() = "test.ai" }
        })
        try {
            val options = GameRoomSettings().apply { aiDifficulty = testCode }
            val field = battleRoomOptionsForm(options).filterIsInstance<DialogFormField.Choice>()
                .single { it.id == "aiDifficulty" }
            assertEquals(testCode.toString(), field.options[field.selectedIndex].value)
            assertTrue(field.options.any { it.value == "4" && it.label == "AI-high" })
            val player = BattleRoomPlayerSnapshot("0", "AI", "1", "A", isAI = true, aiDifficultyOverride = testCode)
            val override = playerConfigForm(player, options, isHost = true)
                .filterIsInstance<DialogFormField.Choice>().single { it.id == "aiDifficulty" }
            assertEquals(testCode.toString(), override.options[override.selectedIndex].value)
        } finally {
            AiRegistry.unregister(testCode)
        }
    }

    @Test
    fun `room AI lists expose the delivery and RSI labels without autopilot`() {
        val options = GameRoomSettings().apply { aiDifficulty = 23 }
        val player = BattleRoomPlayerSnapshot("0", "AI", "1", "A", isAI = true, aiDifficultyOverride = 23)
        val forms = listOf(battleRoomOptionsForm(options), playerConfigForm(player, options, isHost = true))
        for (form in forms) {
            val field = form.filterIsInstance<DialogFormField.Choice>().single { it.id == "aiDifficulty" }
            assertEquals("20", field.options[field.selectedIndex].value)
            val labels = field.options.associate { it.value to it.label }
            assertFalse("6" in labels)
            assertEquals("Hard-up v1", labels["20"])
            assertFalse("23" in labels)
            assertEquals(1, field.options.count { it.label == "Hard-up v1" })
            assertEquals("RSI-test1", labels["22"])
        }
    }
}
