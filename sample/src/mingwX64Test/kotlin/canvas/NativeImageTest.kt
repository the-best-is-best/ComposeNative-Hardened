package canvas

import kotlin.test.Test

class NativeImageTest {
    @Test fun svgAndPngPixels() {
        val image = decodeMark()
        try { verifyPixels(image) } finally { image.close() }
    }
}
