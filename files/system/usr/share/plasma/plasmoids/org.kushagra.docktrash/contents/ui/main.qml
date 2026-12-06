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
    Layout.minimumWidth: 50
    Layout.preferredWidth: 50
    Layout.maximumWidth: 50

    property int itemCount: 0
    property int cmdSeq: 0

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source.indexOf("Trash/files") !== -1) {
                const n = parseInt(String(data["stdout"] || "0").trim(), 10);
                if (!isNaN(n)) root.itemCount = n;
            }
            disconnectSource(source);
        }
    }

    Timer {
        interval: 8000
        running: true
        repeat: true
        triggeredOnStart: true
        onTriggered: execSource.connectSource("sh -c 'ls -1A \"$HOME/.local/share/Trash/files\" 2>/dev/null | wc -l'")
    }

    MouseArea {
        id: hit
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        Accessible.role: Accessible.Button
        Accessible.name: "Trash"
        onClicked: {
            root.cmdSeq = (root.cmdSeq + 1) % 100000;
            execSource.connectSource("nohup /usr/bin/kioclient exec trash:/ >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
        }

        PlasmaCore.ToolTipArea {
            anchors.fill: parent
            z: -1
            mainText: "Trash"
            subText: root.itemCount === 0 ? "Empty" : (root.itemCount + " items")
        }

        Kirigami.Icon {
            width: 55
            height: 55
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.verticalCenter: parent.verticalCenter
            anchors.verticalCenterOffset: 0.5
            source: root.itemCount > 0 ? "user-trash-full" : "user-trash"
            scale: hit.containsMouse ? 1.07 : 1.0
            Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        }
    }
}
