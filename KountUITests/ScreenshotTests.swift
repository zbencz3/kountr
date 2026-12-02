import XCTest

/// Walks the screens a change is most likely to touch and keeps a screenshot of each.
///
/// The pipeline runs this on a pull request's code and on `main`, and puts the two sets side by side so
/// a reviewer can see what a change did without building it (`scripts/pipeline/screenshots.sh`).
/// Each screenshot's name is its file name, so add new ones with the next number.
final class ScreenshotTests: XCTestCase {
    override func setUpWithError() throws {
        continueAfterFailure = false
    }

    @MainActor
    func testCaptureScreens() throws {
        let app = XCUIApplication()
        // Skip the first-launch screen without touching the app's code path for it.
        app.launchArguments += ["-has_seen_onboarding", "YES"]
        app.launch()

        XCTAssertTrue(app.navigationBars["Kountr"].waitForExistence(timeout: 20))
        capture(app, "01-event-list")

        app.buttons["settingsButton"].tap()
        XCTAssertTrue(app.navigationBars["Settings"].waitForExistence(timeout: 10))
        capture(app, "02-settings")

        let whatsNew = app.buttons["whatsNewRow"]
        if !whatsNew.isHittable { app.swipeUp() }
        whatsNew.tap()
        XCTAssertTrue(app.navigationBars["What's New"].waitForExistence(timeout: 10))
        capture(app, "03-whats-new")
    }

    @MainActor
    private func capture(_ app: XCUIApplication, _ name: String) {
        let attachment = XCTAttachment(screenshot: app.screenshot())
        attachment.name = name
        attachment.lifetime = .keepAlways
        add(attachment)
    }
}
