import DesignTokens
import SwiftUI
import XCTest
@testable import Strata

final class StrataTypographyTests: XCTestCase {
    func testTextStyleAllCasesMatchStyleTokensTypographyIDs() throws {
        XCTAssertEqual(
            StrataTextStyle.allCases.map(\.rawValue).sorted(),
            StyleTokens.typographyIDs
        )

        for style in StrataTextStyle.allCases {
            let expected = try StyleTokens.typography(style.rawValue)
            XCTAssertEqual(StrataTypography.token(style), expected)
            XCTAssertEqual(style.token, expected)
            _ = StrataTypography.font(style)
            _ = style.font(weight: .medium, monospacedDigits: true)
        }
    }

    func testTypographyTokensPreserveExpectedScaleAndDigits() {
        XCTAssertEqual(StrataTypography.token(.largeTitle).size, 34)
        XCTAssertEqual(StrataTypography.token(.largeTitle).weight, 700)
        XCTAssertFalse(StrataTypography.token(.largeTitle).monospacedDigits)

        XCTAssertEqual(StrataTypography.token(.title).size, 28)
        XCTAssertEqual(StrataTypography.token(.title2).size, 22)
        XCTAssertEqual(StrataTypography.token(.title3).size, 20)
        XCTAssertEqual(StrataTypography.token(.headline).size, 17)
        XCTAssertEqual(StrataTypography.token(.headline).weight, 600)
        XCTAssertEqual(StrataTypography.token(.body).size, 17)
        XCTAssertEqual(StrataTypography.token(.body).weight, 400)
        XCTAssertEqual(StrataTypography.token(.callout).size, 16)
        XCTAssertEqual(StrataTypography.token(.subheadline).size, 15)
        XCTAssertEqual(StrataTypography.token(.footnote).size, 13)
        XCTAssertEqual(StrataTypography.token(.caption).size, 12)
        XCTAssertEqual(StrataTypography.token(.caption2).size, 11)

        XCTAssertEqual(StrataTypography.token(.number).size, 40)
        XCTAssertEqual(StrataTypography.token(.number).weight, 600)
        XCTAssertTrue(StrataTypography.token(.number).monospacedDigits)
    }

    func testRadiusAllCasesMatchStyleTokensRadiusIDs() throws {
        XCTAssertEqual(
            StrataRadius.allCases.map(\.rawValue).sorted(),
            StyleTokens.radiusIDs
        )

        for radius in StrataRadius.allCases {
            let expected = try CGFloat(StyleTokens.radius(radius.rawValue))
            XCTAssertEqual(radius.cgFloat, expected)
        }

        XCTAssertEqual(StrataRadius.none.cgFloat, 0)
        XCTAssertEqual(StrataRadius.small.cgFloat, 6)
        XCTAssertEqual(StrataRadius.medium.cgFloat, 12)
        XCTAssertEqual(StrataRadius.large.cgFloat, 20)
        XCTAssertEqual(StrataRadius.pill.cgFloat, 999)
    }

    func testSpacingAllCasesMatchStyleTokensSpacingIDs() throws {
        XCTAssertEqual(
            StrataSpacing.allCases.map(\.rawValue).sorted(),
            StyleTokens.spacingIDs
        )

        for spacing in StrataSpacing.allCases {
            let expected = try CGFloat(StyleTokens.spacing(spacing.rawValue))
            XCTAssertEqual(spacing.cgFloat, expected)
        }

        XCTAssertEqual(StrataSpacing.none.cgFloat, 0)
        XCTAssertEqual(StrataSpacing.xs.cgFloat, 4)
        XCTAssertEqual(StrataSpacing.sm.cgFloat, 8)
        XCTAssertEqual(StrataSpacing.md.cgFloat, 12)
        XCTAssertEqual(StrataSpacing.lg.cgFloat, 16)
        XCTAssertEqual(StrataSpacing.xl.cgFloat, 24)
        XCTAssertEqual(StrataSpacing.xxl.cgFloat, 32)
        XCTAssertEqual(StrataSpacing.xxxl.cgFloat, 48)
    }

    @MainActor
    func testViewStrataTextStyleModifierCompilesForAllRoles() {
        for style in StrataTextStyle.allCases {
            let view = Text("Sample 123")
                .strataTextStyle(style)
            XCTAssertNotNil(view)
        }
    }
}
