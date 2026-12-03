import DesignTokens
import SwiftUI

/// Platform-neutral semantic typography roles backed by `StyleTokens`.
public enum StrataTextStyle: String, CaseIterable, Sendable {
    case largeTitle = "typography.large-title"
    case title = "typography.title"
    case title2 = "typography.title2"
    case title3 = "typography.title3"
    case headline = "typography.headline"
    case body = "typography.body"
    case callout = "typography.callout"
    case subheadline = "typography.subheadline"
    case footnote = "typography.footnote"
    case caption = "typography.caption"
    case caption2 = "typography.caption2"
    case number = "typography.number"

    public var token: TypographyToken {
        StrataTypography.token(self)
    }

    public func font(
        weight: Font.Weight? = nil,
        monospacedDigits: Bool? = nil
    ) -> Font {
        StrataTypography.font(self, weight: weight, monospacedDigits: monospacedDigits)
    }
}

/// Resolves `DesignTokens` typography roles into native `.default` SwiftUI fonts.
public enum StrataTypography {
    public static func token(_ style: StrataTextStyle) -> TypographyToken {
        guard let resolved = try? StyleTokens.typography(style.rawValue) else {
            preconditionFailure("Unknown StyleTokens typography ID: \(style.rawValue)")
        }
        return resolved
    }

    public static func font(
        _ style: StrataTextStyle,
        weight: Font.Weight? = nil,
        monospacedDigits: Bool? = nil
    ) -> Font {
        let resolvedToken = token(style)
        let resolvedWeight = weight ?? fontWeight(for: resolvedToken.weight)
        let baseFont: Font
        if style == .number {
            baseFont = .system(
                size: CGFloat(resolvedToken.size),
                weight: resolvedWeight,
                design: .default
            )
        } else {
            baseFont = .system(
                textStyle(for: resolvedToken.relativeTo),
                design: .default
            ).weight(resolvedWeight)
        }
        if monospacedDigits ?? resolvedToken.monospacedDigits {
            return baseFont.monospacedDigit()
        }
        return baseFont
    }

    public static func fontWeight(for weight: Double) -> Font.Weight {
        switch weight {
        case ..<150: return .ultraLight
        case 150..<250: return .thin
        case 250..<350: return .light
        case 350..<450: return .regular
        case 450..<550: return .medium
        case 550..<650: return .semibold
        case 650..<750: return .bold
        case 750..<850: return .heavy
        default: return .black
        }
    }

    public static func textStyle(for relativeTo: String) -> Font.TextStyle {
        switch relativeTo {
        case "largeTitle": return .largeTitle
        case "title": return .title
        case "title2": return .title2
        case "title3": return .title3
        case "headline": return .headline
        case "body": return .body
        case "callout": return .callout
        case "subheadline": return .subheadline
        case "footnote": return .footnote
        case "caption": return .caption
        case "caption2": return .caption2
        default: return .body
        }
    }
}

/// Platform-neutral corner radius roles backed by `StyleTokens.radius`.
public enum StrataRadius: String, CaseIterable, Sendable {
    case none = "radius.none"
    case small = "radius.small"
    case medium = "radius.medium"
    case large = "radius.large"
    case pill = "radius.pill"

    public var cgFloat: CGFloat {
        guard let resolved = try? StyleTokens.radius(rawValue) else {
            preconditionFailure("Unknown StyleTokens radius ID: \(rawValue)")
        }
        return CGFloat(resolved)
    }
}

/// Platform-neutral spacing roles backed by `StyleTokens.spacing`.
public enum StrataSpacing: String, CaseIterable, Sendable {
    case none = "spacing.none"
    case xs = "spacing.xs"
    case sm = "spacing.sm"
    case md = "spacing.md"
    case lg = "spacing.lg"
    case xl = "spacing.xl"
    case xxl = "spacing.xxl"
    case xxxl = "spacing.xxxl"

    public var cgFloat: CGFloat {
        guard let resolved = try? StyleTokens.spacing(rawValue) else {
            preconditionFailure("Unknown StyleTokens spacing ID: \(rawValue)")
        }
        return CGFloat(resolved)
    }
}

public extension View {
    func strataTextStyle(
        _ style: StrataTextStyle,
        weight: Font.Weight? = nil,
        monospacedDigits: Bool? = nil
    ) -> some View {
        font(StrataTypography.font(style, weight: weight, monospacedDigits: monospacedDigits))
    }
}
