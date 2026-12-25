import QtQuick
import QtQuick.Window

// Console-style row highlight. Hovering also shows the row's description, as focus does.
Rectangle {
    required property Item control
    readonly property bool hovered: control.hovered
    radius: 10
    color: control.activeFocus ? "#26ffffff" : hovered ? "#14ffffff" : "transparent"
    border.width: control.activeFocus ? 3 : 0
    border.color: "white"
    onHoveredChanged: {
        const window = control.Window.window;
        if (!window) return;
        if (hovered) window.hoveredRow = control;
        else if (window.hoveredRow === control) window.hoveredRow = null;
    }
}
