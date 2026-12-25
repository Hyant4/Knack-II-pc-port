import QtQuick
import QtQuick.Controls
import QtQuick.Window

MenuItem {
    id: control
    implicitHeight: 44
    opacity: enabled ? 1 : 0.4
    indicator: null
    arrow: null
    onTriggered: Window.window.sound("select")
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Up || event.key === Qt.Key_Down) Window.window.sound("move");
        else if (event.key === Qt.Key_Escape) Window.window.sound("back");
        else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) { click(); event.accepted = true; }
    }
    contentItem: Text {
        leftPadding: 8; text: control.text; color: "white"; elide: Text.ElideRight
        font.family: control.font.family; font.pixelSize: 15
        font.weight: control.checked ? Font.DemiBold : Font.Normal
        verticalAlignment: Text.AlignVCenter
        KnackIcon { visible: control.checked; anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18; symbol: "check"; ink: "white" }
    }
    background: Rectangle {
        radius: 8; color: control.highlighted ? "#26ffffff" : "transparent"
        border.width: control.highlighted ? 2 : 0; border.color: "white"
    }
}
