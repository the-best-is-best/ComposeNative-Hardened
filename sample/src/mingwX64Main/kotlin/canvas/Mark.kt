package canvas

import org.jetbrains.skia.Bitmap
import org.jetbrains.skia.Data
import org.jetbrains.skia.Image
import org.jetbrains.skia.Surface
import org.jetbrains.skia.svg.SVGDOM

// Exercise Skia's XML, vector renderer and PNG codecs through the real Kotlin/Native bindings.
internal fun decodeMark(): Image {
    val svg = """<svg xmlns="http://www.w3.org/2000/svg" width="96" height="96">
        <rect width="96" height="96" fill="#134E4A"/>
        <circle cx="48" cy="48" r="30" fill="#5EEAD4"/>
        <path d="M48 26 L68 64 H28 Z" fill="#134E4A"/>
    </svg>"""
    val data = Data.makeFromBytes(svg.encodeToByteArray())
    val dom = SVGDOM(data)
    val surface = Surface.makeRasterN32Premul(96, 96)
    try {
        check(dom.containerSize.x == 96f && dom.containerSize.y == 96f)
        dom.render(surface.canvas)
        val snapshot = surface.makeImageSnapshot()
        try {
            val encoded = checkNotNull(snapshot.encodeToData())
            try {
                return Image.makeFromEncoded(encoded.bytes)
            } finally { encoded.close() }
        } finally { snapshot.close() }
    } finally {
        surface.close()
        dom.close()
        data.close()
    }
}

internal fun verifyPixels(image: Image) {
    val bitmap = Bitmap.makeFromImage(image)
    try {
        check(bitmap.getColor(2, 2) == 0xFF134E4A.toInt())
        check(bitmap.getColor(48, 20) == 0xFF5EEAD4.toInt())
        check(bitmap.getColor(48, 48) == 0xFF134E4A.toInt())
    } finally { bitmap.close() }
}
