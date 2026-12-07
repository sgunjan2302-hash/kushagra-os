import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: 14
    Layout.preferredWidth: 14
    Layout.maximumWidth: 14

    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5

    Rectangle {
        width: 1
        height: 36
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.horizontalCenterOffset: -3
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: 0
        radius: 0.5
        color: root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.24) : Qt.rgba(1, 1, 1, 0.22)
    }
}
