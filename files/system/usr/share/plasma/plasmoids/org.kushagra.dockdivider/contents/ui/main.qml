import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: 14
    Layout.preferredWidth: 14
    Layout.maximumWidth: 14

    Rectangle {
        width: 1
        height: 36
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.horizontalCenterOffset: -3
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: 0
        radius: 0.5
        color: Qt.rgba(1, 1, 1, 0.22)
    }
}
