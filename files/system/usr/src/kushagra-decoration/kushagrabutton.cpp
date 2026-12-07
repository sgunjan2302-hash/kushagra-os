/*
 * SPDX-FileCopyrightText: 2026 Kushagra OS Authors
 * SPDX-License-Identifier: GPL-2.0-or-later
 */

#include "kushagrabutton.h"
#include "kushagradecoration.h"

#include <KDecoration3/DecoratedWindow>
#include <KDecoration3/DecorationSettings>
#include <KDecoration3/ScaleHelpers>

#include <QHoverEvent>
#include <QMouseEvent>
#include <QPainter>
#include <QPainterPath>
#include <QPen>
#include <QTimer>

#include <algorithm>
#include <cmath>

namespace Kushagra
{

using KDecoration3::DecorationButtonType;

namespace
{
constexpr qreal kButtonHitWidth = 28.0;
constexpr qreal kButtonHitHeight = 24.0;
constexpr qreal kCapsuleWidth = 22.0;
constexpr qreal kCapsuleHeight = 18.0;
constexpr qreal kCapsuleRadius = 5.5;
constexpr int kLongPressMs = 450;

qreal snapHalfPixel(qreal value, qreal scale)
{
    const qreal s = std::max<qreal>(1.0, scale);
    return (std::floor(value * s) + 0.5) / s;
}
} // namespace

Button::Button(DecorationButtonType type, Decoration *deco, QObject *parent)
    : KDecoration3::DecorationButton(type, deco, parent)
{
    auto *w = deco ? deco->window() : nullptr;
    if (w) {
        connect(w, &KDecoration3::DecoratedWindow::activeChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::paletteChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::maximizedChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::iconChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::onAllDesktopsChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::keepAboveChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::keepBelowChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::applicationMenuActiveChanged,
                this, QOverload<>::of(&Button::update));
        connect(w, &KDecoration3::DecoratedWindow::scaleChanged,
                this, QOverload<>::of(&Button::update));
    }

    connect(this, &KDecoration3::DecorationButton::hoveredChanged,
            this, QOverload<>::of(&Button::update));
    connect(this, &KDecoration3::DecorationButton::pressedChanged,
            this, QOverload<>::of(&Button::update));
    connect(this, &KDecoration3::DecorationButton::checkedChanged,
            this, QOverload<>::of(&Button::update));
    connect(this, &KDecoration3::DecorationButton::enabledChanged,
            this, QOverload<>::of(&Button::update));

    if (type == DecorationButtonType::Maximize) {
        m_longPressTimer = new QTimer(this);
        m_longPressTimer->setSingleShot(true);
        m_longPressTimer->setInterval(kLongPressMs);
        connect(m_longPressTimer, &QTimer::timeout, this, [this]() {
            if (!isPressed() || !decoration()) {
                return;
            }
            m_snapHintActive = true;
            decoration()->requestShowToolTip(
                QStringLiteral("Tiling: Right-click for Split · Meta+T for KWin Tiles"));
            update();
        });
    }
}

Button::Button(QObject *parent, const QVariantList &args)
    : Button(args.size() >= 1 ? args.at(0).value<DecorationButtonType>() : DecorationButtonType::Custom,
             args.size() >= 2 ? qobject_cast<Decoration *>(args.at(1).value<KDecoration3::Decoration *>()) : nullptr,
             parent)
{
    setGeometry(QRectF(QPointF(0.0, 0.0), preferredSize()));
}

Button::~Button() = default;

Button *Button::create(DecorationButtonType type,
                       KDecoration3::Decoration *decoration,
                       QObject *parent)
{
    auto *deco = qobject_cast<Decoration *>(decoration);
    if (!deco) {
        return nullptr;
    }

    auto *btn = new Button(type, deco, parent);
    auto *w = deco->window();
    if (!w) {
        return btn;
    }

    switch (type) {
    case DecorationButtonType::Close:
        btn->setVisible(w->isCloseable());
        connect(w, &KDecoration3::DecoratedWindow::closeableChanged, btn, &Button::setVisible);
        break;
    case DecorationButtonType::Maximize:
        btn->setVisible(w->isMaximizeable());
        connect(w, &KDecoration3::DecoratedWindow::maximizeableChanged, btn, &Button::setVisible);
        break;
    case DecorationButtonType::Minimize:
        btn->setVisible(w->isMinimizeable());
        connect(w, &KDecoration3::DecoratedWindow::minimizeableChanged, btn, &Button::setVisible);
        break;
    case DecorationButtonType::ContextHelp:
        btn->setVisible(w->providesContextHelp());
        connect(w, &KDecoration3::DecoratedWindow::providesContextHelpChanged, btn, &Button::setVisible);
        break;
    case DecorationButtonType::Shade:
        btn->setVisible(w->isShadeable());
        connect(w, &KDecoration3::DecoratedWindow::shadeableChanged, btn, &Button::setVisible);
        break;
    case DecorationButtonType::OnAllDesktops:
        btn->setVisible(deco->settings() && deco->settings()->isOnAllDesktopsAvailable());
        if (deco->settings()) {
            connect(deco->settings().get(), &KDecoration3::DecorationSettings::onAllDesktopsAvailableChanged,
                    btn, &Button::setVisible);
        }
        break;
    case DecorationButtonType::ApplicationMenu:
        btn->setVisible(w->hasApplicationMenu());
        connect(w, &KDecoration3::DecoratedWindow::hasApplicationMenuChanged, btn, &Button::setVisible);
        break;
    case DecorationButtonType::ExcludeFromCapture:
        btn->setVisible(w->isExcludedFromCapture() || (deco->settings() && deco->settings()->isAlwaysShowExcludeFromCapture()));
        connect(w, &KDecoration3::DecoratedWindow::excludeFromCaptureChanged, btn, [btn, w, deco]() {
            btn->setVisible(w->isExcludedFromCapture() || (deco->settings() && deco->settings()->isAlwaysShowExcludeFromCapture()));
        });
        break;
    default:
        break;
    }

    return btn;
}

QSizeF Button::preferredSize() const
{
    if (type() == DecorationButtonType::Spacer) {
        return QSizeF(10.0, kButtonHitHeight);
    }
    const qreal scale = (decoration() && decoration()->window()) ? decoration()->window()->scale() : 1.0;
    return KDecoration3::snapToPixelGrid(QSizeF(kButtonHitWidth, kButtonHitHeight), scale);
}

void Button::setPadding(const QMarginsF &padding)
{
    m_padding = padding;
}

QMarginsF Button::padding() const
{
    return m_padding;
}

void Button::hoverEnterEvent(QHoverEvent *event)
{
    KDecoration3::DecorationButton::hoverEnterEvent(event);
    if (type() == DecorationButtonType::Maximize && decoration()) {
        decoration()->requestShowToolTip(
            QStringLiteral("Maximize / Restore · Right-click: Split · Meta+T: KWin Tiles"));
    }
}

void Button::hoverLeaveEvent(QHoverEvent *event)
{
    m_snapHintActive = false;
    if (m_longPressTimer) {
        m_longPressTimer->stop();
    }
    if (type() == DecorationButtonType::Maximize && decoration()) {
        decoration()->requestHideToolTip();
    }
    KDecoration3::DecorationButton::hoverLeaveEvent(event);
}

void Button::mousePressEvent(QMouseEvent *event)
{
    if (type() == DecorationButtonType::Maximize && event) {
        if (event->button() == Qt::RightButton) {
            m_snapHintActive = true;
            if (decoration()) {
                decoration()->requestShowToolTip(
                    QStringLiteral("Tile / Horizontal Maximize · Press Meta+T for Tile Grid"));
            }
            update();
        } else if (event->button() == Qt::LeftButton && m_longPressTimer) {
            m_longPressTimer->start();
        }
    }
    KDecoration3::DecorationButton::mousePressEvent(event);
}

void Button::mouseReleaseEvent(QMouseEvent *event)
{
    if (m_longPressTimer) {
        m_longPressTimer->stop();
    }
    m_snapHintActive = false;
    KDecoration3::DecorationButton::mouseReleaseEvent(event);
    update();
}

void Button::paint(QPainter *painter, const QRectF &repaintArea)
{
    Q_UNUSED(repaintArea);

    auto *deco = qobject_cast<Decoration *>(decoration());
    if (!deco || !deco->window()) {
        return;
    }
    if (type() == DecorationButtonType::Spacer) {
        return;
    }

    const auto *w = deco->window();
    const qreal scale = std::max<qreal>(1.0, w->scale());
    const QRectF contentRect = geometry().marginsRemoved(m_padding);
    const QSizeF capsuleSize = KDecoration3::snapToPixelGrid(QSizeF(kCapsuleWidth, kCapsuleHeight), scale);

    if (type() == DecorationButtonType::Menu) {
        const qreal iconSize = KDecoration3::snapToPixelGrid(16.0, scale);
        const QPointF topLeft = KDecoration3::snapToPixelGrid(
            QPointF(contentRect.center().x() - iconSize * 0.5,
                    contentRect.center().y() - iconSize * 0.5),
            scale);
        const QRectF iconRect(topLeft, QSizeF(iconSize, iconSize));
        if (isHovered() || isPressed()) {
            const QRectF capsuleRect(
                KDecoration3::snapToPixelGrid(
                    QPointF(contentRect.center().x() - capsuleSize.width() * 0.5,
                            contentRect.center().y() - capsuleSize.height() * 0.5),
                    scale),
                capsuleSize);
            painter->save();
            painter->setRenderHint(QPainter::Antialiasing, true);
            drawPillCapsule(painter, capsuleRect, deco->foregroundColor(), deco->isLightScheme());
            painter->restore();
        }
        w->icon().paint(painter, iconRect.toRect(), Qt::AlignCenter,
                        w->isActive() ? QIcon::Normal : QIcon::Disabled);
        return;
    }

    const QPointF capsuleTopLeft = KDecoration3::snapToPixelGrid(
        QPointF(contentRect.center().x() - capsuleSize.width() * 0.5,
                contentRect.center().y() - capsuleSize.height() * 0.5),
        scale);
    const QRectF capsuleRect(capsuleTopLeft, capsuleSize);

    const bool isLight = deco->isLightScheme();
    QColor fg = deco->foregroundColor();
    if (!isEnabled()) {
        fg.setAlphaF(0.28);
    } else if (!w->isActive() && !isHovered() && !isPressed()) {
        fg.setAlphaF(0.48);
    } else if (isHovered() || isPressed()) {
        fg.setAlphaF(1.0);
    } else {
        fg.setAlphaF(0.86);
    }

    painter->save();
    painter->setRenderHint(QPainter::Antialiasing, true);

    drawPillCapsule(painter, capsuleRect, fg, isLight);
    drawGlyph(painter, capsuleRect, fg, scale);

    painter->restore();
}

void Button::drawPillCapsule(QPainter *painter,
                             const QRectF &capsuleRect,
                             const QColor &fg,
                             bool isLight) const
{
    const bool activeHover = isHovered() && isEnabled();
    const bool activePress = isPressed() && isEnabled();
    const bool isCheckedToggle = isChecked() &&
        (type() == DecorationButtonType::OnAllDesktops ||
         type() == DecorationButtonType::KeepAbove ||
         type() == DecorationButtonType::KeepBelow ||
         type() == DecorationButtonType::Shade ||
         type() == DecorationButtonType::ExcludeFromCapture ||
         (type() == DecorationButtonType::ApplicationMenu &&
          decoration() && decoration()->window() && decoration()->window()->isApplicationMenuActive()));

    const bool isMaximizeCue = (type() == DecorationButtonType::Maximize && isEnabled());

    QColor fill = Qt::transparent;
    QColor stroke = Qt::transparent;

    if (activePress || m_snapHintActive) {
        fill = isLight ? QColor(11, 17, 32, 38) : QColor(255, 255, 255, 51);
        stroke = isLight ? QColor(11, 17, 32, 46) : QColor(255, 255, 255, 62);
    } else if (activeHover) {
        fill = isLight ? QColor(11, 17, 32, 21) : QColor(255, 255, 255, 31);
        stroke = isLight ? QColor(11, 17, 32, 28) : QColor(255, 255, 255, 38);
    } else if (isCheckedToggle) {
        fill = isLight ? QColor(11, 17, 32, 16) : QColor(255, 255, 255, 24);
        stroke = isLight ? QColor(11, 17, 32, 24) : QColor(255, 255, 255, 32);
    } else if (isMaximizeCue) {
        // Subtle muted pill cue for maximize snap & KWin Meta+T tiling affordance
        fill = isLight ? QColor(11, 17, 32, 8) : QColor(255, 255, 255, 11);
        stroke = isLight ? QColor(11, 17, 32, 18) : QColor(255, 255, 255, 22);
    } else {
        Q_UNUSED(fg);
        return;
    }

    painter->setPen(stroke.alpha() > 0 ? QPen(stroke, 1.0) : Qt::NoPen);
    painter->setBrush(fill);
    painter->drawRoundedRect(capsuleRect.adjusted(0.5, 0.5, -0.5, -0.5), kCapsuleRadius, kCapsuleRadius);
}

void Button::drawGlyph(QPainter *painter,
                       const QRectF &capsuleRect,
                       const QColor &fg,
                       qreal scale) const
{
    const QPointF c = capsuleRect.center();
    const qreal strokeWidth = std::max<qreal>(1.25, KDecoration3::snapToPixelGrid(1.35, scale));

    QPen pen(fg, strokeWidth, Qt::SolidLine, Qt::RoundCap, Qt::RoundJoin);
    painter->setPen(pen);
    painter->setBrush(Qt::NoBrush);

    switch (type()) {
    case DecorationButtonType::Close: {
        const qreal half = 3.75;
        painter->drawLine(QPointF(c.x() - half, c.y() - half),
                          QPointF(c.x() + half, c.y() + half));
        painter->drawLine(QPointF(c.x() + half, c.y() - half),
                          QPointF(c.x() - half, c.y() + half));
        break;
    }
    case DecorationButtonType::Minimize: {
        const qreal y = snapHalfPixel(c.y(), scale);
        painter->drawLine(QPointF(c.x() - 4.25, y), QPointF(c.x() + 4.25, y));
        break;
    }
    case DecorationButtonType::Maximize: {
        const bool isMaximized = decoration() && decoration()->window() && decoration()->window()->isMaximized();
        if (isMaximized) {
            // Precision overlapping dual-square restore glyph
            const QRectF front(c.x() - 4.0, c.y() - 2.0, 6.2, 6.2);
            QPainterPath backPath;
            backPath.addRoundedRect(QRectF(c.x() - 1.8, c.y() - 4.2, 6.2, 6.2), 1.3, 1.3);
            QPainterPath clipOut;
            clipOut.addRoundedRect(front.adjusted(-0.8, -0.8, 0.8, 0.8), 1.6, 1.6);
            painter->drawPath(backPath.subtracted(clipOut));
            painter->drawRoundedRect(front, 1.3, 1.3);
        } else {
            // Precision monochrome square glyph
            const QRectF sq(c.x() - 4.0, c.y() - 4.0, 8.0, 8.0);
            painter->drawRoundedRect(sq, 1.6, 1.6);
            if (isHovered() || isPressed() || m_snapHintActive) {
                // Subtle center tiling split tick inside hovered/pressed maximize capsule
                QColor tick = fg;
                tick.setAlphaF(fg.alphaF() * 0.45);
                painter->setPen(QPen(tick, 1.0, Qt::SolidLine, Qt::RoundCap));
                const qreal xMid = snapHalfPixel(c.x(), scale);
                painter->drawLine(QPointF(xMid, c.y() - 2.0), QPointF(xMid, c.y() + 2.0));
            }
        }
        break;
    }
    case DecorationButtonType::ApplicationMenu: {
        const qreal x0 = c.x() - 4.5;
        const qreal x1 = c.x() + 4.5;
        for (const qreal dy : {-3.0, 0.0, 3.0}) {
            const qreal y = snapHalfPixel(c.y() + dy, scale);
            painter->drawLine(QPointF(x0, y), QPointF(x1, y));
        }
        break;
    }
    case DecorationButtonType::OnAllDesktops: {
        painter->drawEllipse(c, 4.0, 4.0);
        if (isChecked()) {
            painter->setPen(Qt::NoPen);
            painter->setBrush(fg);
            painter->drawEllipse(c, 1.75, 1.75);
        } else {
            painter->drawPoint(c);
        }
        break;
    }
    case DecorationButtonType::KeepAbove: {
        QPainterPath chev;
        chev.moveTo(c.x() - 3.6, c.y() + 2.2);
        chev.lineTo(c.x(), c.y() - 1.6);
        chev.lineTo(c.x() + 3.6, c.y() + 2.2);
        painter->drawPath(chev);
        const qreal yBar = snapHalfPixel(c.y() - 3.4, scale);
        painter->drawLine(QPointF(c.x() - 3.6, yBar), QPointF(c.x() + 3.6, yBar));
        break;
    }
    case DecorationButtonType::KeepBelow: {
        QPainterPath chev;
        chev.moveTo(c.x() - 3.6, c.y() - 2.2);
        chev.lineTo(c.x(), c.y() + 1.6);
        chev.lineTo(c.x() + 3.6, c.y() - 2.2);
        painter->drawPath(chev);
        const qreal yBar = snapHalfPixel(c.y() + 3.4, scale);
        painter->drawLine(QPointF(c.x() - 3.6, yBar), QPointF(c.x() + 3.6, yBar));
        break;
    }
    case DecorationButtonType::Shade: {
        const qreal yBar = snapHalfPixel(c.y() - 3.2, scale);
        painter->drawLine(QPointF(c.x() - 4.0, yBar), QPointF(c.x() + 4.0, yBar));
        QPainterPath chev;
        chev.moveTo(c.x() - 3.2, c.y() + 0.5);
        chev.lineTo(c.x(), c.y() + 3.4);
        chev.lineTo(c.x() + 3.2, c.y() + 0.5);
        painter->drawPath(chev);
        break;
    }
    case DecorationButtonType::ContextHelp: {
        QPainterPath q;
        q.arcMoveTo(c.x() - 2.4, c.y() - 4.0, 4.8, 4.2, 160.0);
        q.arcTo(c.x() - 2.4, c.y() - 4.0, 4.8, 4.2, 160.0, -215.0);
        q.lineTo(c.x(), c.y() + 1.3);
        painter->drawPath(q);
        painter->drawPoint(QPointF(c.x(), c.y() + 3.6));
        break;
    }
    case DecorationButtonType::ExcludeFromCapture: {
        painter->drawRoundedRect(QRectF(c.x() - 4.0, c.y() - 3.0, 8.0, 6.0), 2.5, 2.5);
        painter->drawLine(QPointF(c.x() - 4.2, c.y() + 3.8), QPointF(c.x() + 4.2, c.y() - 3.8));
        break;
    }
    default:
        break;
    }
}

} // namespace Kushagra
