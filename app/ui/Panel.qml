import QtQuick
import QtQuick.Layouts

Rectangle {
    default property alias content: layout.data
    property string heading: ""
    color: "#0d1929"
    border.color: "#21374d"
    radius: 14
    implicitHeight: layout.implicitHeight + 36
    implicitWidth: 240

    ColumnLayout {
        id: layout
        anchors.fill: parent
        anchors.margins: 18
        spacing: 12
        Text {
            visible: parent.parent.heading !== ""
            text: parent.parent.heading
            color: "#9ab2c9"
            font.pixelSize: 13
            font.weight: Font.DemiBold
            font.letterSpacing: 1.1
        }
    }
}
