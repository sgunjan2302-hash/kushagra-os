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
    Layout.minimumWidth: 20
    Layout.preferredWidth: 20
    Layout.maximumWidth: 20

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
        width: 20
        height: 22
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "AI Companion"
        onClicked: {
            root.cmdSeq = (root.cmdSeq + 1) % 100000;
            execSource.connectSource("nohup /usr/bin/k-ai-drawer >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
        }

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            z: -1
            mainText: "AI साथी"
            subText: "0 MB idle until clicked"
        }

        Rectangle {
            anchors.fill: parent
            radius: 5
            color: hit.containsMouse
                ? (root.lightSurface ? Qt.rgba(0.08, 0.12, 0.20, 0.12) : Qt.rgba(1, 1, 1, 0.14))
                : "transparent"
        }

        Rectangle {
            anchors.centerIn: parent
            width: 17
            height: 17
            radius: 8.5
            visible: root.lightSurface
            color: Qt.rgba(0.06, 0.14, 0.28, 0.24)
            border.width: 1
            border.color: Qt.rgba(0.06, 0.18, 0.40, 0.28)
        }

        Image {
            anchors.centerIn: parent
            width: 16
            height: 16
            source: Qt.resolvedUrl("aiorb.svg")
            sourceSize.width: 32
            sourceSize.height: 32
            fillMode: Image.PreserveAspectFit
            smooth: true
        }
    }
}
