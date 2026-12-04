import QtQuick

Canvas {
    id: art
    property real angle: 0
    property real level: 0
    property string stateName: "Idle"
    property bool reduced: false
    property color glow: stateName === "Error" ? "#ff5263"
                         : stateName === "Awaiting confirmation" ? "#ffb547"
                         : stateName === "Speaking" ? "#00e5a0"
                         : stateName === "Sleeping" ? "#55748e"
                         : stateName === "Thinking" || stateName === "Processing" ? "#6c96ff" : "#00d9ff"
    onAngleChanged: requestPaint()
    onLevelChanged: requestPaint()
    onGlowChanged: requestPaint()
    NumberAnimation on angle {
        from: 0
        to: 6.2831853
        duration: art.stateName === "Idle" ? 18000 : 6500
        loops: Animation.Infinite
        running: art.visible && !art.reduced && art.stateName !== "Sleeping"
    }
    onPaint: {
        let c = getContext("2d")
        c.reset()
        let r = Math.min(width, height) / 2 - 12
        if (r <= 0) return
        c.translate(width / 2, height / 2)
        let bloom = c.createRadialGradient(0, 0, 0, 0, 0, r)
        bloom.addColorStop(0, "#235e85")
        bloom.addColorStop(0.52, "#132f4a")
        bloom.addColorStop(1, "#0d1929")
        c.fillStyle = bloom
        c.fillRect(-r, -r, 2*r, 2*r)
        for (let i = 0; i < 48; i++) {
            c.save()
            c.rotate(i * Math.PI / 24)
            c.strokeStyle = i % 4 === 0 ? glow : "#304d66"
            c.beginPath()
            c.moveTo(0, -r)
            c.lineTo(0, -r + (i % 4 === 0 ? 7 : 3))
            c.stroke()
            c.restore()
        }
        for (let i = 1; i < 5; i++) {
            c.strokeStyle = i === 3 ? "#386887" : "#233f59"
            c.beginPath()
            c.arc(0, 0, r * (0.28 + i * 0.14), 0, Math.PI * 2)
            c.stroke()
        }
        c.lineWidth = 3
        c.strokeStyle = glow
        for (let i = 0; i < 3; i++) {
            let start = angle + i * Math.PI * 2 / 3
            c.beginPath()
            c.arc(0, 0, r * .78, start, start + 1.3)
            c.stroke()
        }
        c.lineWidth = 2
        c.beginPath()
        for (let i = 0; i <= 6; i++) {
            let a = i * Math.PI / 3 - Math.PI / 2
            let radius = r * (0.30 + .12 * level)
            let x = Math.cos(a) * radius
            let y = Math.sin(a) * radius
            if (i === 0) c.moveTo(x, y)
            else c.lineTo(x, y)
        }
        c.fillStyle = "#174366"
        c.fill()
        c.stroke()
        c.fillStyle = "#e8f7ff"
        c.beginPath()
        c.arc(0, 0, r * .08 + r * .06 * level, 0, Math.PI * 2)
        c.fill()
    }
}
