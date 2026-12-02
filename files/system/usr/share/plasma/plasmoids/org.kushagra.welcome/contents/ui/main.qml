import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PC3
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    Plasmoid.status: Plasmoid.configuration.dismissed ? PlasmaCore.Types.HiddenStatus : PlasmaCore.Types.ActiveStatus

    readonly property bool isDismissed: Boolean(Plasmoid.configuration.dismissed)

    Layout.minimumWidth: isDismissed ? 0 : 320
    Layout.preferredWidth: isDismissed ? 0 : 352
    Layout.maximumWidth: isDismissed ? 0 : 400
    Layout.minimumHeight: isDismissed ? 0 : cardCol.implicitHeight + 44
    Layout.preferredHeight: isDismissed ? 0 : cardCol.implicitHeight + 44

    visible: !isDismissed

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source.indexOf("welcome-dismissed") !== -1 && data["exit code"] === 0) {
                Plasmoid.configuration.dismissed = true;
                Plasmoid.configuration.writeConfig();
            }
            disconnectSource(source);
        }
    }

    Component.onCompleted: {
        execSource.connectSource("test -f \"${XDG_CONFIG_HOME:-$HOME/.config}/kushagra/welcome-dismissed\"");
    }

    property string greetingLine: "Welcome back."
    property string formattedDate: Qt.formatDate(new Date(), "dddd, MMMM d")

    function updateClockStrings() {
        const now = new Date();
        const hr = now.getHours();
        if (hr < 12) {
            greetingLine = "Good morning.";
        } else if (hr < 17) {
            greetingLine = "Good afternoon.";
        } else {
            greetingLine = "Good evening.";
        }
        formattedDate = Qt.formatDate(now, "dddd, MMMM d");
    }

    Timer {
        interval: 60000
        running: !root.isDismissed
        repeat: true
        triggeredOnStart: true
        onTriggered: root.updateClockStrings()
    }

    Rectangle {
        anchors.fill: parent
        visible: !root.isDismissed
        radius: 22
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.16) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.07) }
        }
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.20)

        ColumnLayout {
            id: cardCol
            anchors.fill: parent
            anchors.margins: 22
            spacing: 8

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    Layout.fillWidth: true
                    text: "A CALMER WAY TO COMPUTE"
                    color: "#C8DFFF"
                    font.family: "Inter"
                    font.pixelSize: 10
                    font.weight: Font.Bold
                    font.letterSpacing: 1.6
                    elide: Text.ElideRight
                }

                MouseArea {
                    id: closeBtn
                    width: 22
                    height: 22
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        Plasmoid.configuration.dismissed = true;
                        Plasmoid.configuration.writeConfig();
                        execSource.connectSource("cfg=\"${XDG_CONFIG_HOME:-$HOME/.config}/kushagra\"; mkdir -p \"$cfg\" && touch \"$cfg/welcome-dismissed\"");
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 11
                        color: closeBtn.containsMouse ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(1, 1, 1, 0.10)
                    }

                    Text {
                        anchors.centerIn: parent
                        text: "×"
                        color: "#F7F9FF"
                        font.pixelSize: 13
                        font.weight: Font.Bold
                    }

                    PC3.ToolTip.visible: closeBtn.containsMouse
                    PC3.ToolTip.text: "Dismiss welcome card"
                }
            }

            Text {
                Layout.fillWidth: true
                text: root.greetingLine + "\nWelcome to your space."
                color: "#F7F9FF"
                font.family: "Inter"
                font.pixelSize: 22
                font.weight: Font.Bold
                lineHeight: 1.15
                wrapMode: Text.WordWrap
            }

            Text {
                Layout.fillWidth: true
                Layout.topMargin: 2
                text: "Everything you need, right where you expect it. Open Launchpad or Control Center while KUSHAGRA keeps things simple."
                color: Qt.rgba(0.96, 0.97, 1.0, 0.72)
                font.family: "Inter"
                font.pixelSize: 12
                lineHeight: 1.45
                wrapMode: Text.WordWrap
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.topMargin: 8
                Layout.bottomMargin: 4
                height: 1
                color: Qt.rgba(1, 1, 1, 0.14)
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    Layout.fillWidth: true
                    text: root.formattedDate
                    color: Qt.rgba(1, 1, 1, 0.78)
                    font.family: "Inter"
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }

                MouseArea {
                    id: exploreArea
                    Layout.preferredHeight: 22
                    Layout.preferredWidth: exploreLabel.implicitWidth + 12
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: execSource.connectSource("nohup /usr/bin/kushagra-control-center >/dev/null 2>&1 &")

                    Rectangle {
                        anchors.fill: parent
                        radius: 6
                        color: exploreArea.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : "transparent"
                    }

                    Text {
                        id: exploreLabel
                        anchors.centerIn: parent
                        text: "EXPLORE CONTROL ↗"
                        color: "#C7E7FF"
                        font.family: "Inter"
                        font.pixelSize: 10
                        font.weight: Font.Bold
                        font.letterSpacing: 0.6
                    }
                }
            }
        }
    }
}
