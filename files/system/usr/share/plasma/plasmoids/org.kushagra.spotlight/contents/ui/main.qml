import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    Layout.fillWidth: false
    Layout.fillHeight: true
    Layout.minimumWidth: 18
    Layout.preferredWidth: 18
    Layout.maximumWidth: 18

    property int cmdSeq: 0

    readonly property color fgColor: Kirigami.Theme.textColor
    readonly property bool lightSurface: fgColor.r <= 0.5

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source);
        }
    }

    MouseArea {
        id: hit
        anchors.centerIn: parent
        width: 18
        height: 22
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "Spotlight Search"
        onClicked: {
            root.cmdSeq = (root.cmdSeq + 1) % 100000;
            execSource.connectSource("nohup /usr/bin/qdbus-qt6 org.kde.krunner /App display >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
        }

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            z: -1
            mainText: "Spotlight Search"
            subText: "Search apps, files, and commands"
        }

        Rectangle {
            anchors.fill: parent
            radius: 5
            color: hit.containsMouse
                ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.12) : Qt.rgba(1, 1, 1, 0.14))
                : "transparent"
        }

        Kirigami.Icon {
            anchors.centerIn: parent
            width: 15
            height: 15
            source: Qt.resolvedUrl("spotlight.svg")
            isMask: true
            color: root.fgColor
        }
    }
}
