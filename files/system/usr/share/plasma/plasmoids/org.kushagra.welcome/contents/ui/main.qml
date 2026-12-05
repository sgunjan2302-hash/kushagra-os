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
    Plasmoid.status: Plasmoid.configuration.dismissed ? PlasmaCore.Types.HiddenStatus : PlasmaCore.Types.ActiveStatus

    readonly property bool isDismissed: Boolean(Plasmoid.configuration.dismissed)

    Layout.minimumWidth: isDismissed ? 0 : 320
    Layout.preferredWidth: isDismissed ? 0 : 352
    Layout.maximumWidth: isDismissed ? 0 : 400
    Layout.minimumHeight: isDismissed ? 0 : Math.max(260, cardCol.implicitHeight + 44)
    Layout.preferredHeight: isDismissed ? 0 : Math.max(268, cardCol.implicitHeight + 44)

    visible: !isDismissed
    property int cmdSeq: 0

    P5Support.DataSource {
        id: execSource
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            if (source.indexOf("test -f") === 0 && source.indexOf("welcome-dismissed") !== -1 && data["exit code"] === 0) {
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

    Kirigami.ShadowedRectangle {
        anchors.fill: parent
        visible: !root.isDismissed
        radius: 23
        color: "#D90E1629"
        shadow.size: 28
        shadow.xOffset: 0
        shadow.yOffset: 10
        shadow.color: Qt.rgba(0.01, 0.03, 0.10, 0.24)
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.22)

        Rectangle {
            anchors.fill: parent
            radius: 23
            gradient: Gradient {
                orientation: Gradient.Vertical
                GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.10) }
                GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.02) }
            }
        }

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
                    color: "#CFE3FF"
                    font.family: "sans-serif"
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
                    Accessible.role: Accessible.Button
                    Accessible.name: "Dismiss welcome card"
                    onClicked: {
                        Plasmoid.configuration.dismissed = true;
                        Plasmoid.configuration.writeConfig();
                        root.cmdSeq = (root.cmdSeq + 1) % 100000;
                        execSource.connectSource("cfg=\"${XDG_CONFIG_HOME:-$HOME/.config}/kushagra\"; mkdir -p \"$cfg\" && touch \"$cfg/welcome-dismissed\" # kseq=" + root.cmdSeq);
                    }

                    PlasmaCore.ToolTipArea {
                        anchors.fill: parent
                        z: -1
                        mainText: "Dismiss welcome card"
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 11
                        color: closeBtn.containsMouse ? Qt.rgba(1, 1, 1, 0.24) : Qt.rgba(1, 1, 1, 0.12)
                    }

                    Text {
                        anchors.centerIn: parent
                        text: "×"
                        color: "#F7F9FF"
                        font.pixelSize: 13
                        font.weight: Font.Bold
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                text: root.greetingLine + "\nWelcome to your space."
                color: "#F7F9FF"
                font.family: "sans-serif"
                font.pixelSize: 23
                font.weight: Font.Bold
                font.letterSpacing: -0.9
                lineHeight: 1.15
                wrapMode: Text.WordWrap
            }

            Text {
                Layout.fillWidth: true
                Layout.topMargin: 2
                text: "Focus on your work while KUSHAGRA handles the rest. Launch Control Center or Ai साथी whenever you need them."
                color: Qt.rgba(0.97, 0.98, 1.0, 0.92)
                font.family: "sans-serif"
                font.pixelSize: 12
                lineHeight: 1.5
                wrapMode: Text.WordWrap
            }

            Flow {
                Layout.fillWidth: true
                Layout.topMargin: 4
                spacing: 6

                Repeater {
                    model: [
                        { "id": "sathi", "label": "Ask Ai साथी", "icon": "applications-science", "accent": true },
                        { "id": "theme", "label": "Light / Dark", "icon": "preferences-desktop-theme", "accent": false },
                        { "id": "ctrl",  "label": "Settings", "icon": "configure", "accent": false }
                    ]
                    delegate: MouseArea {
                        required property var modelData
                        width: chipRow.implicitWidth + 18
                        height: 24
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData.label
                        onClicked: {
                            root.cmdSeq = (root.cmdSeq + 1) % 100000;
                            if (modelData.id === "sathi") {
                                execSource.connectSource("nohup /usr/bin/k-ai-drawer >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
                            } else if (modelData.id === "theme") {
                                execSource.connectSource("sh -c 't=$(/usr/bin/kushagra-ui-mode status --json 2>/dev/null | grep -q \"\\\"mica_theme\\\": *\\\"light\\\"\" && echo dark || echo light); nohup /usr/bin/kushagra-ui-mode theme \"$t\" >/dev/null 2>&1 &' # kseq=" + root.cmdSeq);
                            } else {
                                execSource.connectSource("nohup /usr/bin/kushagra-control-center >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
                            }
                        }

                        Rectangle {
                            anchors.fill: parent
                            radius: 12
                            color: modelData.accent
                                ? (parent.containsMouse ? Qt.rgba(1.0, 0.60, 0.20, 0.34) : Qt.rgba(1.0, 0.60, 0.20, 0.22))
                                : (parent.containsMouse ? Qt.rgba(1, 1, 1, 0.20) : Qt.rgba(1, 1, 1, 0.11))
                            border.width: 1
                            border.color: modelData.accent ? Qt.rgba(1.0, 0.60, 0.20, 0.72) : Qt.rgba(1, 1, 1, 0.22)
                        }

                        RowLayout {
                            id: chipRow
                            anchors.centerIn: parent
                            spacing: 5
                            Kirigami.Icon {
                                Layout.preferredWidth: 12
                                Layout.preferredHeight: 12
                                source: modelData.icon
                                isMask: true
                                color: "#F7F9FF"
                            }
                            Text {
                                id: chipTxt
                                text: modelData.label
                                color: "#F7F9FF"
                                font.family: "sans-serif"
                                font.pixelSize: 11
                                font.weight: Font.DemiBold
                            }
                        }
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.topMargin: 8
                Layout.bottomMargin: 4
                height: 1
                color: Qt.rgba(1, 1, 1, 0.16)
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    Layout.fillWidth: true
                    text: root.formattedDate
                    color: Qt.rgba(1, 1, 1, 0.88)
                    font.family: "sans-serif"
                    font.pixelSize: 11
                    elide: Text.ElideRight
                }

                MouseArea {
                    id: exploreArea
                    Layout.preferredHeight: 22
                    Layout.preferredWidth: exploreLabel.implicitWidth + 12
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    Accessible.role: Accessible.Button
                    Accessible.name: "Explore Kushagra Control Center"
                    onClicked: {
                        root.cmdSeq = (root.cmdSeq + 1) % 100000;
                        execSource.connectSource("nohup /usr/bin/kushagra-control-center >/dev/null 2>&1 & # kseq=" + root.cmdSeq);
                    }

                    Rectangle {
                        anchors.fill: parent
                        radius: 6
                        color: exploreArea.containsMouse ? Qt.rgba(1, 1, 1, 0.18) : "transparent"
                    }

                    Text {
                        id: exploreLabel
                        anchors.centerIn: parent
                        text: "EXPLORE CONTROL ↗"
                        color: "#C7E7FF"
                        font.family: "sans-serif"
                        font.pixelSize: 10
                        font.weight: Font.Bold
                        font.letterSpacing: 0.6
                    }
                }
            }
        }
    }
}
