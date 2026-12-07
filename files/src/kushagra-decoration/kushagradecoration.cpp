/*
 * SPDX-FileCopyrightText: 2026 Kushagra OS Authors
 * SPDX-License-Identifier: GPL-2.0-or-later
 */

#include "kushagradecoration.h"
#include "kushagrabutton.h"

#include <KDecoration3/DecoratedWindow>
#include <KDecoration3/DecorationButtonGroup>
#include <KDecoration3/DecorationSettings>
#include <KDecoration3/DecorationShadow>
#include <KDecoration3/ScaleHelpers>

#include <KConfigGroup>
#include <KPluginFactory>
#include <KSharedConfig>

#include <QFontMetricsF>
#include <QImage>
#include <QPainter>
#include <QPainterPath>
#include <QPalette>
#include <QStringList>
#include <QTimer>

#include <algorithm>
#include <cmath>
#include <vector>

K_PLUGIN_FACTORY_WITH_JSON(
    KushagraDecoFactory,
    "kushagradecoration.json",
    registerPlugin<Kushagra::Decoration>();
    registerPlugin<Kushagra::Button>();
    registerPlugin<Kushagra::ThemeProvider>();
)

namespace Kushagra
{

namespace
{

constexpr qreal kCornerRadius = 14.0;
constexpr qreal kOutlineThickness = 1.0;
constexpr qreal kTitleBarHeight = 36.0;
constexpr qreal kTitleBarHeightMaximized = 32.0;
constexpr qreal kSideMargin = 10.0;
constexpr qreal kButtonSpacing = 4.0;

QColor parseSchemeRgb(const KConfigGroup &group, const char *key, const QColor &fallback = QColor())
{
    const QString raw = group.readEntry(QString::fromLatin1(key), QString());
    if (raw.isEmpty()) {
        return fallback;
    }
    const QStringList parts = raw.split(QLatin1Char(','));
    if (parts.size() >= 3) {
        bool rOk = false;
        bool gOk = false;
        bool bOk = false;
        const int r = parts[0].trimmed().toInt(&rOk);
        const int g = parts[1].trimmed().toInt(&gOk);
        const int b = parts[2].trimmed().toInt(&bOk);
        if (rOk && gOk && bOk) {
            return QColor(std::clamp(r, 0, 255), std::clamp(g, 0, 255), std::clamp(b, 0, 255));
        }
    }
    const QColor named(raw.trimmed());
    return named.isValid() ? named : fallback;
}

int g_decorationCount = 0;
std::shared_ptr<KDecoration3::DecorationShadow> g_activeShadow;
std::shared_ptr<KDecoration3::DecorationShadow> g_inactiveShadow;

void boxBlurHorizontal(const std::vector<uint8_t> &src,
                       std::vector<uint8_t> &dst,
                       int w,
                       int h,
                       int radius)
{
    if (radius <= 0) {
        dst = src;
        return;
    }
    const int diam = radius * 2 + 1;
    for (int y = 0; y < h; ++y) {
        const int row = y * w;
        int sum = 0;
        for (int i = -radius; i <= radius; ++i) {
            const int x = std::clamp(i, 0, w - 1);
            sum += src[static_cast<size_t>(row + x)];
        }
        for (int x = 0; x < w; ++x) {
            dst[static_cast<size_t>(row + x)] = static_cast<uint8_t>(sum / diam);
            const int addX = std::clamp(x + radius + 1, 0, w - 1);
            const int remX = std::clamp(x - radius, 0, w - 1);
            sum += src[static_cast<size_t>(row + addX)] - src[static_cast<size_t>(row + remX)];
        }
    }
}

void boxBlurVertical(const std::vector<uint8_t> &src,
                     std::vector<uint8_t> &dst,
                     int w,
                     int h,
                     int radius)
{
    if (radius <= 0) {
        dst = src;
        return;
    }
    const int diam = radius * 2 + 1;
    for (int x = 0; x < w; ++x) {
        int sum = 0;
        for (int i = -radius; i <= radius; ++i) {
            const int y = std::clamp(i, 0, h - 1);
            sum += src[static_cast<size_t>(y * w + x)];
        }
        for (int y = 0; y < h; ++y) {
            dst[static_cast<size_t>(y * w + x)] = static_cast<uint8_t>(sum / diam);
            const int addY = std::clamp(y + radius + 1, 0, h - 1);
            const int remY = std::clamp(y - radius, 0, h - 1);
            sum += src[static_cast<size_t>(addY * w + x)] - src[static_cast<size_t>(remY * w + x)];
        }
    }
}

std::shared_ptr<KDecoration3::DecorationShadow> buildSharedShadow(bool active)
{
    const int padLeft = active ? 24 : 18;
    const int padTop = active ? 16 : 12;
    const int padRight = active ? 24 : 18;
    const int padBottom = active ? 32 : 22;
    const int yOffset = active ? 8 : 5;
    const int blurRadius = active ? 10 : 7;
    const int peakAlpha = active ? 92 : 48;

    const int cornerInset = 18;
    const int stretchSpan = 6;
    const int winW = cornerInset * 2 + stretchSpan;
    const int winH = cornerInset * 2 + stretchSpan;
    const int imgW = padLeft + winW + padRight;
    const int imgH = padTop + winH + padBottom;

    QImage mask(imgW, imgH, QImage::Format_ARGB32_Premultiplied);
    mask.fill(Qt::transparent);
    {
        QPainter mp(&mask);
        mp.setRenderHint(QPainter::Antialiasing, true);
        mp.setPen(Qt::NoPen);
        mp.setBrush(Qt::black);
        mp.drawRoundedRect(QRectF(padLeft, padTop + yOffset, winW, winH),
                           kCornerRadius, kCornerRadius);
    }

    const int pixelCount = imgW * imgH;
    std::vector<uint8_t> alphaA(static_cast<size_t>(pixelCount), 0);
    std::vector<uint8_t> alphaB(static_cast<size_t>(pixelCount), 0);
    for (int y = 0; y < imgH; ++y) {
        const QRgb *line = reinterpret_cast<const QRgb *>(mask.constScanLine(y));
        for (int x = 0; x < imgW; ++x) {
            alphaA[static_cast<size_t>(y * imgW + x)] = static_cast<uint8_t>(qAlpha(line[x]));
        }
    }

    // 3-pass separable box blur approximates a soft Gaussian drop shadow once per session
    for (int pass = 0; pass < 3; ++pass) {
        boxBlurHorizontal(alphaA, alphaB, imgW, imgH, blurRadius);
        boxBlurVertical(alphaB, alphaA, imgW, imgH, blurRadius);
    }

    QImage shadowImg(imgW, imgH, QImage::Format_ARGB32_Premultiplied);
    shadowImg.fill(Qt::transparent);
    for (int y = 0; y < imgH; ++y) {
        QRgb *outLine = reinterpret_cast<QRgb *>(shadowImg.scanLine(y));
        for (int x = 0; x < imgW; ++x) {
            const int blurred = alphaA[static_cast<size_t>(y * imgW + x)];
            const int a = (blurred * peakAlpha) / 255;
            if (a > 0) {
                // Cool slate shadow tint (#020612) premultiplied for zero halo fringing
                const int r = (2 * a) / 255;
                const int g = (6 * a) / 255;
                const int b = (18 * a) / 255;
                outLine[x] = qRgba(r, g, b, a);
            }
        }
    }

    // Punch out the interior window surface (leaving 1px overlap at rounded boundary)
    {
        QPainter sp(&shadowImg);
        sp.setRenderHint(QPainter::Antialiasing, true);
        sp.setCompositionMode(QPainter::CompositionMode_Clear);
        sp.setPen(Qt::NoPen);
        sp.setBrush(Qt::transparent);
        sp.drawRoundedRect(QRectF(padLeft + 1.0, padTop + 1.0, winW - 2.0, winH - 2.0),
                           kCornerRadius - 1.0, kCornerRadius - 1.0);
    }

    auto shadow = std::make_shared<KDecoration3::DecorationShadow>();
    shadow->setShadow(shadowImg);
    shadow->setPadding(QMarginsF(padLeft, padTop, padRight, padBottom));
    shadow->setInnerShadowRect(QRectF(padLeft + cornerInset,
                                      padTop + cornerInset,
                                      stretchSpan,
                                      stretchSpan));
    return shadow;
}

std::shared_ptr<KDecoration3::DecorationShadow> sharedShadow(bool active)
{
    if (active) {
        if (!g_activeShadow) {
            g_activeShadow = buildSharedShadow(true);
        }
        return g_activeShadow;
    }
    if (!g_inactiveShadow) {
        g_inactiveShadow = buildSharedShadow(false);
    }
    return g_inactiveShadow;
}

} // namespace

Decoration::Decoration(QObject *parent, const QVariantList &args)
    : KDecoration3::Decoration(parent, args)
{
    ++g_decorationCount;
}

Decoration::~Decoration()
{
    --g_decorationCount;
    if (g_decorationCount <= 0) {
        g_decorationCount = 0;
        g_activeShadow.reset();
        g_inactiveShadow.reset();
    }
}

bool Decoration::init()
{
    auto *w = window();
    auto s = settings();
    if (!w || !s) {
        return false;
    }

    connect(s.get(), &KDecoration3::DecorationSettings::reconfigured,
            this, &Decoration::reconfigure);
    connect(s.get(), &KDecoration3::DecorationSettings::fontChanged, this, [this]() {
        recalculateGeometry();
        updateTitleBar();
        updateButtonsGeometry();
        update();
    });
    connect(s.get(), &KDecoration3::DecorationSettings::borderSizeChanged, this, [this]() {
        recalculateGeometry();
        update();
    });
    connect(s.get(), &KDecoration3::DecorationSettings::spacingChanged, this, [this]() {
        recalculateGeometry();
        updateButtonsGeometry();
        update();
    });
    connect(s.get(), &KDecoration3::DecorationSettings::alphaChannelSupportedChanged, this, [this]() {
        recalculateGeometry();
        update();
    });
    connect(s.get(), &KDecoration3::DecorationSettings::decorationButtonsLeftChanged,
            this, &Decoration::updateButtonsGeometryDelayed);
    connect(s.get(), &KDecoration3::DecorationSettings::decorationButtonsRightChanged,
            this, &Decoration::updateButtonsGeometryDelayed);

    connect(this, &KDecoration3::Decoration::bordersChanged, this, [this]() {
        updateTitleBar();
        updateButtonsGeometry();
        update();
    });

    connect(w, &KDecoration3::DecoratedWindow::activeChanged, this, [this]() {
        recalculateGeometry();
        updateShadow();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::paletteChanged, this, [this]() {
        recalculateGeometry();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::maximizedChanged, this, [this]() {
        recalculateGeometry();
        updateTitleBar();
        updateButtonsGeometry();
        updateShadow();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::maximizedHorizontallyChanged, this, [this]() {
        recalculateGeometry();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::maximizedVerticallyChanged, this, [this]() {
        recalculateGeometry();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::adjacentScreenEdgesChanged, this, [this]() {
        recalculateGeometry();
        updateTitleBar();
        updateButtonsGeometry();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::shadedChanged, this, [this]() {
        recalculateGeometry();
        updateButtonsGeometry();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::sizeChanged, this, [this]() {
        updateTitleBar();
        updateButtonsGeometry();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::nextScaleChanged, this, [this]() {
        recalculateGeometry();
        updateTitleBar();
        updateButtonsGeometry();
    });
    connect(w, &KDecoration3::DecoratedWindow::scaleChanged, this, [this]() {
        updateTitleBar();
        updateButtonsGeometry();
        update();
    });
    connect(w, &KDecoration3::DecoratedWindow::captionChanged, this, [this]() {
        if (style() == KDecoration3::Style::Titled) {
            update(titleBar());
        }
    });

    if (style() == KDecoration3::Style::Titled) {
        createButtons();
    }

    reconfigure();
    return true;
}

bool Decoration::isLightScheme() const
{
    const auto *w = window();
    if (!w) {
        return !m_hasSchemeColors || m_schemeIsLight;
    }
    const QColor winBg = w->palette().color(QPalette::Active, QPalette::Window);
    if (m_hasSchemeColors) {
        // Respect explicitly dark apps on a Light desktop, but prevent stale Light palettes from overriding Deep Mode
        if (m_schemeIsLight && winBg.isValid() && winBg.lightnessF() < 0.45) {
            return false;
        }
        return m_schemeIsLight;
    }
    return winBg.lightnessF() >= 0.5;
}

QColor Decoration::surfaceColor() const
{
    const auto *w = window();
    if (!w) {
        return m_hasSchemeColors ? m_schemeBgActive : QColor(247, 249, 252);
    }

    const bool targetLight = isLightScheme();
    const QPalette::ColorGroup group = w->isActive() ? QPalette::Active : QPalette::Inactive;
    QColor bg = w->palette().color(group, QPalette::Window);
    if (m_hasSchemeColors && (!bg.isValid() || (bg.lightnessF() >= 0.5) != targetLight) && targetLight == m_schemeIsLight) {
        bg = w->isActive() ? m_schemeBgActive : m_schemeBgInactive;
    }
    if (!bg.isValid()) {
        bg = w->color(w->isActive() ? KDecoration3::ColorGroup::Active : KDecoration3::ColorGroup::Inactive,
                      KDecoration3::ColorRole::TitleBar);
    }
    if (!bg.isValid()) {
        bg = targetLight ? QColor(247, 249, 252) : QColor(14, 17, 23);
    }
    bg.setAlpha(255);
    return bg;
}

QColor Decoration::foregroundColor() const
{
    const auto *w = window();
    if (!w) {
        return m_hasSchemeColors ? m_schemeFgActive : QColor(15, 23, 42);
    }

    const bool targetLight = isLightScheme();
    const QPalette::ColorGroup group = w->isActive() ? QPalette::Active : QPalette::Inactive;
    QColor fg = w->palette().color(group, QPalette::WindowText);
    const QColor palBg = w->palette().color(group, QPalette::Window);
    if (m_hasSchemeColors && (!fg.isValid() || !palBg.isValid() || (palBg.lightnessF() >= 0.5) != targetLight)
        && targetLight == m_schemeIsLight) {
        fg = w->isActive() ? m_schemeFgActive : m_schemeFgInactive;
    }
    if (!fg.isValid()) {
        fg = w->color(w->isActive() ? KDecoration3::ColorGroup::Active : KDecoration3::ColorGroup::Inactive,
                      KDecoration3::ColorRole::Foreground);
    }
    if (!fg.isValid()) {
        fg = targetLight ? QColor(15, 23, 42) : QColor(242, 245, 250);
    }
    if (!w->isActive()) {
        fg.setAlphaF(0.62);
    }
    return fg;
}

QColor Decoration::outlineColor() const
{
    if (m_highContrast) {
        return isLightScheme()
            ? QColor::fromRgbF(11.0 / 255.0, 17.0 / 255.0, 32.0 / 255.0, 0.45)
            : QColor::fromRgbF(1.0, 1.0, 1.0, 0.55);
    }
    if (isLightScheme()) {
        // rgba(11, 17, 32, 0.12)
        return QColor::fromRgbF(11.0 / 255.0, 17.0 / 255.0, 32.0 / 255.0, 0.12);
    }
    // rgba(255, 255, 255, 0.16)
    return QColor::fromRgbF(1.0, 1.0, 1.0, 0.16);
}

QFont Decoration::resolvedTitleFont() const
{
    QFont f = settings() ? settings()->font() : QFont();
    if (f.family().trimmed().isEmpty()) {
        f.setFamily(QStringLiteral("Inter"));
        f.setPointSize(10);
        f.setWeight(QFont::DemiBold);
    }
    return f;
}

qreal Decoration::titleBarHeightForScale(qreal scale) const
{
    const auto *w = window();
    if (!w || style() == KDecoration3::Style::Shadow) {
        return 0.0;
    }
    const qreal baseHeight = w->isMaximized() ? kTitleBarHeightMaximized : kTitleBarHeight;
    const QFontMetricsF fm(resolvedTitleFont());
    const qreal minForFont = std::ceil(fm.height()) + 12.0;
    return KDecoration3::snapToPixelGrid(std::max(baseHeight, minForFont), scale);
}

qreal Decoration::sideBorderSizeForScale(qreal scale) const
{
    const auto *w = window();
    if (!w || !settings() || style() == KDecoration3::Style::Shadow || w->isMaximized()) {
        return 0.0;
    }

    switch (settings()->borderSize()) {
    case KDecoration3::BorderSize::None:
    case KDecoration3::BorderSize::NoSides:
        return 0.0;
    case KDecoration3::BorderSize::Tiny:
        return KDecoration3::snapToPixelGrid(2.0, scale);
    case KDecoration3::BorderSize::Normal:
        return KDecoration3::snapToPixelGrid(4.0, scale);
    case KDecoration3::BorderSize::Large:
        return KDecoration3::snapToPixelGrid(6.0, scale);
    case KDecoration3::BorderSize::VeryLarge:
        return KDecoration3::snapToPixelGrid(8.0, scale);
    case KDecoration3::BorderSize::Huge:
        return KDecoration3::snapToPixelGrid(10.0, scale);
    case KDecoration3::BorderSize::VeryHuge:
        return KDecoration3::snapToPixelGrid(12.0, scale);
    case KDecoration3::BorderSize::Oversized:
        return KDecoration3::snapToPixelGrid(18.0, scale);
    }
    return 0.0;
}

void Decoration::reconfigure()
{
    const auto cfg = KSharedConfig::openConfig(QStringLiteral("kdeglobals"));
    cfg->reparseConfiguration();
    const KConfigGroup kdeGroup(cfg, QStringLiteral("KDE"));
    m_highContrast = kdeGroup.readEntry(QStringLiteral("contrast"), 4) >= 7;

    const KConfigGroup generalGroup(cfg, QStringLiteral("General"));
    const QString schemeName = generalGroup.readEntry(QStringLiteral("ColorScheme"), QStringLiteral("KushagraLight"));
    const KConfigGroup winGroup(cfg, QStringLiteral("Colors:Window"));
    const KConfigGroup wmGroup(cfg, QStringLiteral("WM"));

    m_schemeBgActive = parseSchemeRgb(winGroup, "BackgroundNormal",
                                      parseSchemeRgb(wmGroup, "activeBackground"));
    m_schemeBgInactive = parseSchemeRgb(winGroup, "BackgroundAlternate",
                                        parseSchemeRgb(wmGroup, "inactiveBackground", m_schemeBgActive));
    m_schemeFgActive = parseSchemeRgb(winGroup, "ForegroundNormal",
                                      parseSchemeRgb(wmGroup, "activeForeground"));
    m_schemeFgInactive = parseSchemeRgb(winGroup, "ForegroundInactive",
                                        parseSchemeRgb(wmGroup, "inactiveForeground", m_schemeFgActive));
    m_hasSchemeColors = m_schemeBgActive.isValid() && m_schemeFgActive.isValid();
    if (m_hasSchemeColors) {
        m_schemeIsLight = m_schemeBgActive.lightnessF() >= 0.5;
    } else {
        m_schemeIsLight = !schemeName.contains(QStringLiteral("Deep"), Qt::CaseInsensitive)
                       && !schemeName.contains(QStringLiteral("Dark"), Qt::CaseInsensitive);
    }

    recalculateGeometry();
    updateTitleBar();
    updateButtonsGeometry();
    updateShadow();
    update();
}

void Decoration::recalculateGeometry()
{
    const auto *w = window();
    if (!w) {
        return;
    }

    const qreal scale = std::max<qreal>(1.0, w->nextScale());
    const bool maximized = w->isMaximized();
    const bool alphaSupported = !settings() || settings()->isAlphaChannelSupported();

    if (style() == KDecoration3::Style::Shadow) {
        setBorders(QMarginsF(0.0, 0.0, 0.0, 0.0));
        setOpaque(false);
    } else {
        const qreal top = titleBarHeightForScale(scale);
        const qreal side = sideBorderSizeForScale(scale);
        const qreal bottom = (w->isShaded() || w->isMaximizedVertically()) ? 0.0 : side;
        setBorders(QMarginsF(w->isMaximizedHorizontally() ? 0.0 : side,
                             top,
                             w->isMaximizedHorizontally() ? 0.0 : side,
                             bottom));
        setOpaque(maximized || !alphaSupported);
    }

    const qreal extSize = KDecoration3::snapToPixelGrid(
        settings() ? std::max<qreal>(6.0, settings()->largeSpacing()) : 8.0, scale);
    const qreal extTop = w->isMaximizedVertically() ? 0.0 : extSize;
    const qreal extSides = w->isMaximizedHorizontally() ? 0.0 : extSize;
    const qreal extBottom = w->isMaximizedVertically() ? 0.0 : extSize;
    setResizeOnlyBorders(QMarginsF(extSides, extTop, extSides, extBottom));

    if (maximized || !alphaSupported) {
        setBorderRadius(KDecoration3::BorderRadius(0.0));
        setBorderOutline(KDecoration3::BorderOutline());
    } else {
        const KDecoration3::BorderRadius radius(kCornerRadius, kCornerRadius, kCornerRadius, kCornerRadius);
        setBorderRadius(radius);
        setBorderOutline(KDecoration3::BorderOutline(kOutlineThickness, outlineColor(), radius));
    }
}

void Decoration::updateTitleBar()
{
    const auto *w = window();
    if (!w || style() == KDecoration3::Style::Shadow) {
        setTitleBar(QRectF());
        return;
    }
    const qreal scale = w->scale() > 0.0 ? w->scale() : std::max<qreal>(1.0, w->nextScale());
    const qreal width = KDecoration3::snapToPixelGrid(size().width(), scale);
    const qreal top = borderTop();
    setTitleBar(QRectF(0.0, 0.0, width, top));
}

void Decoration::createButtons()
{
    m_leftButtons = new KDecoration3::DecorationButtonGroup(
        KDecoration3::DecorationButtonGroup::Position::Left, this, &Button::create);
    m_rightButtons = new KDecoration3::DecorationButtonGroup(
        KDecoration3::DecorationButtonGroup::Position::Right, this, &Button::create);

    connect(m_leftButtons, &KDecoration3::DecorationButtonGroup::geometryChanged,
            this, &Decoration::updateButtonsGeometry);
    connect(m_rightButtons, &KDecoration3::DecorationButtonGroup::geometryChanged,
            this, &Decoration::updateButtonsGeometry);
}

void Decoration::updateButtonsGeometryDelayed()
{
    QTimer::singleShot(0, this, &Decoration::updateButtonsGeometry);
}

void Decoration::updateButtonsGeometry()
{
    if (m_updatingButtons || style() == KDecoration3::Style::Shadow || !m_leftButtons || !m_rightButtons || !window()) {
        return;
    }

    m_updatingButtons = true;
    const auto *w = window();
    const qreal scale = w->scale() > 0.0 ? w->scale() : std::max<qreal>(1.0, w->nextScale());
    const qreal topH = borderTop();
    const bool maximized = w->isMaximized();
    const qreal sidePad = KDecoration3::snapToPixelGrid(kSideMargin, scale);
    const qreal spacing = KDecoration3::snapToPixelGrid(kButtonSpacing, scale);

    auto configureButton = [scale, topH, maximized](KDecoration3::DecorationButton *rawBtn) {
        auto *btn = static_cast<Button *>(rawBtn);
        const QSizeF pref = btn->preferredSize();
        const qreal vPad = std::max<qreal>(0.0, KDecoration3::snapToPixelGrid((topH - pref.height()) * 0.5, scale));
        if (maximized) {
            btn->setPadding(QMarginsF(0.0, vPad, 0.0, vPad));
            btn->setGeometry(QRectF(0.0, 0.0, pref.width(), topH));
        } else {
            btn->setPadding(QMarginsF());
            btn->setGeometry(QRectF(0.0, 0.0, pref.width(), pref.height()));
        }
    };

    const auto leftList = m_leftButtons->buttons();
    for (auto *rawBtn : leftList) {
        configureButton(rawBtn);
    }
    m_leftButtons->setSpacing(spacing);
    if (!leftList.isEmpty()) {
        const qreal firstH = leftList.constFirst()->geometry().height();
        const qreal yPos = maximized ? 0.0 : std::max<qreal>(0.0, KDecoration3::snapToPixelGrid((topH - firstH) * 0.5, scale));
        m_leftButtons->setPos(QPointF(sidePad + borderLeft(), yPos));
    } else {
        m_leftButtons->setPos(QPointF(sidePad + borderLeft(), 0.0));
    }

    const auto rightList = m_rightButtons->buttons();
    for (auto *rawBtn : rightList) {
        configureButton(rawBtn);
    }
    m_rightButtons->setSpacing(spacing);
    if (!rightList.isEmpty()) {
        const qreal firstH = rightList.constFirst()->geometry().height();
        const qreal yPos = maximized ? 0.0 : std::max<qreal>(0.0, KDecoration3::snapToPixelGrid((topH - firstH) * 0.5, scale));
        const qreal groupW = m_rightButtons->geometry().width();
        const qreal xPos = std::max<qreal>(0.0, KDecoration3::snapToPixelGrid(size().width() - groupW - sidePad - borderRight(), scale));
        m_rightButtons->setPos(QPointF(xPos, yPos));
    } else {
        m_rightButtons->setPos(QPointF(size().width() - sidePad - borderRight(), 0.0));
    }

    m_updatingButtons = false;
    update();
}

void Decoration::updateShadow()
{
    const auto *w = window();
    if (!w || w->isMaximized()) {
        setShadow(nullptr);
        return;
    }
    setShadow(sharedShadow(w->isActive()));
}

QRectF Decoration::captionRect() const
{
    const auto *w = window();
    if (!w || style() == KDecoration3::Style::Shadow) {
        return QRectF();
    }

    const qreal scale = std::max<qreal>(1.0, w->scale());
    const qreal gap = KDecoration3::snapToPixelGrid(kSideMargin, scale);

    const qreal leftLimit = (m_leftButtons && !m_leftButtons->buttons().isEmpty())
        ? (m_leftButtons->geometry().right() + gap)
        : (borderLeft() + gap);

    const qreal rightLimit = (m_rightButtons && !m_rightButtons->buttons().isEmpty())
        ? (m_rightButtons->geometry().left() - gap)
        : (size().width() - borderRight() - gap);

    const qreal availW = std::max<qreal>(0.0, rightLimit - leftLimit);
    if (availW <= 0.0) {
        return QRectF();
    }

    const QFontMetricsF fm(resolvedTitleFont());
    const qreal textW = fm.horizontalAdvance(w->caption());
    const qreal centeredLeft = (size().width() - textW) * 0.5;
    const qreal centeredRight = centeredLeft + textW;

    if (centeredLeft >= leftLimit && centeredRight <= rightLimit) {
        return QRectF(0.0, 0.0, size().width(), borderTop());
    }
    return QRectF(leftLimit, 0.0, availW, borderTop());
}

void Decoration::paint(QPainter *painter, const QRectF &repaintArea)
{
    if (!painter || !window()) {
        return;
    }

    // Shadow-only CSD windows rely purely on shared DecorationShadow + BorderRadius + BorderOutline
    if (style() == KDecoration3::Style::Shadow) {
        return;
    }

    const auto *w = window();
    const bool maximized = w->isMaximized();
    const bool alphaSupported = !settings() || settings()->isAlphaChannelSupported();

    const QRectF fullRect = rect();
    if (!fullRect.intersects(repaintArea)) {
        return;
    }

    painter->save();
    painter->setRenderHint(QPainter::Antialiasing, true);
    painter->setPen(Qt::NoPen);
    painter->setBrush(surfaceColor());

    if (maximized || !alphaSupported) {
        painter->drawRect(fullRect);
    } else {
        QPainterPath path;
        path.addRoundedRect(fullRect, kCornerRadius, kCornerRadius);
        painter->drawPath(path);
    }
    painter->restore();

    // Paint titlebar caption (zero horizontal separator seam between titlebar and window body)
    const QRectF titleRect(0.0, 0.0, size().width(), borderTop());
    if (titleRect.intersects(repaintArea)) {
        const QRectF capRect = captionRect();
        if (capRect.width() > 4.0 && capRect.height() > 4.0) {
            painter->save();
            painter->setRenderHint(QPainter::TextAntialiasing, true);
            const QFont font = resolvedTitleFont();
            painter->setFont(font);
            painter->setPen(foregroundColor());
            const QFontMetricsF fm(font);
            const QString elided = fm.elidedText(w->caption(), Qt::ElideMiddle, capRect.width());
            painter->drawText(capRect, Qt::AlignCenter | Qt::TextSingleLine, elided);
            painter->restore();
        }

        if (m_leftButtons) {
            m_leftButtons->paint(painter, repaintArea);
        }
        if (m_rightButtons) {
            m_rightButtons->paint(painter, repaintArea);
        }
    }
}

ThemeProvider::ThemeProvider(QObject *parent, const QVariantList &args)
    : KDecoration3::DecorationThemeProvider(parent)
{
    Q_UNUSED(args);
}

ThemeProvider::~ThemeProvider() = default;

QList<KDecoration3::DecorationThemeMetaData> ThemeProvider::themes() const
{
    KDecoration3::DecorationThemeMetaData meta;
    meta.setVisibleName(QStringLiteral("Kushagra"));
    meta.setThemeName(QStringLiteral("kushagra"));
    meta.setPluginId(QStringLiteral("org.kushagra.decoration"));
    meta.setBorderSize(KDecoration3::BorderSize::None);
    return {meta};
}

} // namespace Kushagra

#include "kushagradecoration.moc"
