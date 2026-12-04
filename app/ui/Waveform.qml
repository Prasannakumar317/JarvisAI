import QtQuick

Canvas {
    id: audio
    property var samples: []
    property color stroke: "#00d9ff"
    onSamplesChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onPaint: {
        let ctx = getContext("2d")
        ctx.reset()
        ctx.strokeStyle = "#25465c"
        ctx.beginPath()
        ctx.moveTo(0, height / 2)
        ctx.lineTo(width, height / 2)
        ctx.stroke()
        if (!samples.length) return
        let stride = width / samples.length
        ctx.strokeStyle = stroke
        ctx.lineWidth = Math.max(1, Math.min(3, stride / 2))
        ctx.beginPath()
        for (let i = 0; i < samples.length; i++) {
            let x = (i + 0.5) * stride
            let size = samples[i] * height * 0.46
            ctx.moveTo(x, height / 2 - size)
            ctx.lineTo(x, height / 2 + size)
        }
        ctx.stroke()
    }
}
