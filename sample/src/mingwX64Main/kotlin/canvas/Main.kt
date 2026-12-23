@file:OptIn(kotlinx.cinterop.ExperimentalForeignApi::class)

package canvas

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toComposeImageBitmap
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.rememberWindowState
import com.compose.sdl.Window
import com.compose.sdl.nativeComposeApp
import platform.posix.fflush

private class Trace(private val enabled: Boolean) {
    private var lastFrame = ""

    fun event(message: String) {
        if (enabled) {
            println("CANVAS $message")
            fflush(null)
        }
    }

    fun frame(message: String) {
        if (enabled && message != lastFrame) {
            event("DRAW $message")
            lastFrame = message
        }
    }

    fun Modifier.target(name: String) = if (!enabled) this else onGloballyPositioned {
        val center = it.boundsInWindow().center
        event("TARGET $name ${center.x.toInt()} ${center.y.toInt()}")
    }
}

fun main(args: Array<String>) {
    val trace = Trace("--smoke" in args)
    nativeComposeApp {
        val state = rememberWindowState(size = DpSize(840.dp, 620.dp))
        Window(
            onCloseRequest = { trace.event("CLOSE"); exitApplication() },
            title = "Native Canvas",
            state = state
        ) {
            Studio(trace)
        }
    }
    trace.event("EXIT")
}

@Composable
private fun Studio(trace: Trace) = with(trace) {
    var rtl by remember { mutableStateOf(false) }
    var zoom by remember { mutableStateOf(false) }
    var dark by remember { mutableStateOf(false) }
    val field = rememberTextFieldState()
    val focus = remember { FocusRequester() }
    val density = LocalDensity.current
    val scale = if (zoom) 1.25f else 1f
    val mode = (if (rtl) "RTL" else "LTR") + (if (dark) " DARK" else " LIGHT")
    val count = field.text.length
    val mark = remember {
        val image = decodeMark()
        try {
            verifyPixels(image)
            event("SVG PNG OK")
            image.toComposeImageBitmap()
        } finally { image.close() }
    }
    val palette = if (dark) darkColorScheme(
        primary = Color(0xFF5EEAD4), onPrimary = Color(0xFF083D39),
        background = Color(0xFF0B2023), surface = Color(0xFF153137),
        onSurface = Color(0xFFE3F2EF), onBackground = Color(0xFFE3F2EF)
    ) else lightColorScheme(
        primary = Color(0xFF11635B), onPrimary = Color.White,
        background = Color(0xFFF0F5F4), surface = Color.White,
        onSurface = Color(0xFF102F32), onBackground = Color(0xFF102F32)
    )
    CompositionLocalProvider(
        LocalLayoutDirection provides if (rtl) LayoutDirection.Rtl else LayoutDirection.Ltr,
        LocalDensity provides Density(density.density * scale, density.fontScale)
    ) {
        MaterialTheme(colorScheme = palette) {
            Column(
                Modifier.fillMaxSize().background(palette.background).drawWithContent {
                    drawContent()
                    frame("$mode $scale $count ${size.width.toInt()} ${size.height.toInt()}")
                }.verticalScroll(rememberScrollState()).padding(28.dp),
                verticalArrangement = Arrangement.spacedBy(20.dp)
            ) {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Image(mark, null, Modifier.size(52.dp).clip(RoundedCornerShape(15.dp)))
                    Spacer(Modifier.width(16.dp))
                    Text("Native Canvas", color = palette.onBackground,
                        style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
                }
                Surface(shape = RoundedCornerShape(24.dp), modifier = Modifier.fillMaxWidth()) {
                    Column(Modifier.padding(24.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                        Text(if (rtl) "معاينة النص" else "Type preview",
                            color = palette.primary, style = MaterialTheme.typography.titleMedium)
                        val preview = field.text.toString().ifBlank {
                            if (rtl) "أهلاً بالعالم" else "Hello, world"
                        }
                        Text(preview, Modifier.fillMaxWidth(), style = MaterialTheme.typography.headlineLarge,
                            fontWeight = FontWeight.SemiBold, onTextLayout = {
                                event("TEXT ${it.getBidiRunDirection(0)} ${it.size.height}")
                            })
                        Text("العربية   ·   Latin   ·   Ελληνικά   ·   ١٢٣", color = palette.primary)
                        OutlinedTextField(
                            state = field, label = { Text(if (rtl) "اكتب هنا" else "Try your own text") },
                            modifier = Modifier.fillMaxWidth().focusRequester(focus).target("input")
                        )
                    }
                }
                FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { rtl = !rtl }, modifier = Modifier.target("language")) {
                        Text(if (rtl) "English" else "العربية")
                    }
                    OutlinedButton(onClick = { zoom = !zoom }, modifier = Modifier.target("scale")) {
                        Text(if (zoom) "100%" else "125%")
                    }
                    OutlinedButton(onClick = { dark = !dark }, modifier = Modifier.target("theme")) {
                        Text(if (rtl) { if (dark) "فاتح" else "داكن" } else if (dark) "Light" else "Dark")
                    }
                }
            }
        }
    }
    LaunchedEffect(Unit) { focus.requestFocus() }
}
