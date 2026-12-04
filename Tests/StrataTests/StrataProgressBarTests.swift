import DesignTokens
import SwiftUI
import XCTest
@testable import Strata

final class StrataProgressBarTests: XCTestCase {
    func testFiniteRangeNormalizesWithoutOverflow() {
        let cases: [(Double, Double, Double)] = [
            (-20, 100, 0), (0, 100, 0), (50, 100, 50), (100, 100, 100),
            (200, 100, 100), (-Double.greatestFiniteMagnitude, 1, 0),
            (Double.greatestFiniteMagnitude, 1, 1),
            (Double.leastNonzeroMagnitude, Double.leastNonzeroMagnitude, Double.leastNonzeroMagnitude),
            (Double.greatestFiniteMagnitude, Double.greatestFiniteMagnitude, Double.greatestFiniteMagnitude)
        ]
        for (input, total, expected) in cases {
            let progress = StrataProgressBarValue(value: input, total: total)
            XCTAssertEqual(progress.value, expected)
            XCTAssertEqual(progress.total, total)
        }
    }

    func testNilRemainsIndeterminateWithExplicitTotal() {
        let progress = StrataProgressBarValue(value: nil, total: 200)
        XCTAssertNil(progress.value)
        XCTAssertEqual(progress.total, 200)
    }

    func testPreconditionPolicyRejectsUndefinedInputs() {
        for total in [0, -1, Double.nan, .infinity, -.infinity] {
            XCTAssertFalse(StrataProgressBarValue.accepts(value: 0, total: total))
            XCTAssertFalse(StrataProgressBarValue.accepts(value: nil, total: total))
        }
        for value in [Double.nan, .infinity, -.infinity] {
            XCTAssertFalse(StrataProgressBarValue.accepts(value: value, total: 100))
        }
        for value: Double? in [nil, -1, 0, 50, 100, 101] {
            XCTAssertTrue(StrataProgressBarValue.accepts(value: value, total: 100))
        }
    }

    @MainActor
    func testPublicConstructionAcrossStatesBrandsAndModes() throws {
        for brand in ["ocean", "graphite"] {
            for mode in Theme.allCases {
                let theme = try StrataTheme(theme: mode, brand: brand)
                for value: Double? in [0, 50, 100, nil] {
                    _ = StrataProgressBar(theme: theme, value: value, total: 100) {
                        Label("Synthetic progress", systemImage: "tray")
                    } currentValueLabel: {
                        VStack { Text("Caller-formatted status"); Text("Localized detail") }
                    }
                }
            }
        }
    }

    func testStatusMetricBadgeAcceptsZeroOfZeroEmptyStateWhilePreservingProgressBarLock() {
        XCTAssertFalse(StrataProgressBarValue.accepts(value: 0, total: 0))
        XCTAssertTrue(StrataStatusMetricBadge.accepts(completed: 0, total: 0))
        XCTAssertFalse(StrataStatusMetricBadge.accepts(completed: nil, total: 0))
        XCTAssertFalse(StrataStatusMetricBadge.accepts(completed: 1, total: 0))
        XCTAssertFalse(StrataStatusMetricBadge.accepts(completed: -1, total: 0))
        XCTAssertFalse(StrataStatusMetricBadge.accepts(completed: 0, total: -1))
        XCTAssertFalse(StrataStatusMetricBadge.accepts(completed: .nan, total: 0))
        XCTAssertFalse(StrataStatusMetricBadge.accepts(completed: 0, total: .nan))
        XCTAssertTrue(StrataStatusMetricBadge.accepts(completed: 3, total: 5))
        XCTAssertTrue(StrataStatusMetricBadge.accepts(completed: nil, total: 5))
    }

    @MainActor
    func testStatusMetricBadgeZeroOfZeroInitializesAndRendersAcrossThemes() throws {
        for brand in ["ocean", "graphite", "strata-blue"] {
            for mode in Theme.allCases {
                let theme = try StrataTheme(theme: mode, brand: brand)
                let badge = StrataStatusMetricBadge(theme: theme, value: "0/0", progress: 0, total: 0)
                _ = badge.body
                if #available(macOS 13, iOS 16, *) {
                    let renderer = ImageRenderer(content: badge.padding(4).background(theme.surface))
                    renderer.scale = 2
                    let image = try XCTUnwrap(renderer.cgImage)
                    XCTAssertGreaterThan(image.width, 0)
                    XCTAssertGreaterThanOrEqual(image.height, 48)
                }
            }
        }
    }
}
