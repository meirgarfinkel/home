// SPDX-License-Identifier: AGPL-3.0-or-later
@testable import HomePix
import XCTest

final class SetupTests: XCTestCase {
    func testStartingUntilTailscaleSays() { XCTAssertEqual(setupState(signIn: "", paired: false, askedPhotos: false), .starting) }
    func testASignInLinkMeansSignIn() {
        XCTAssertEqual(setupState(signIn: "https://login.tailscale.com/a/x", paired: false, askedPhotos: false), .signIn("https://login.tailscale.com/a/x"))
    }
    func testSignedOutAgainEvenWhenPaired() {
        XCTAssertEqual(setupState(signIn: "https://login.tailscale.com/a/y", paired: true, askedPhotos: true), .signIn("https://login.tailscale.com/a/y"))
    }
    func testInButNotPairedMeansScan() { XCTAssertEqual(setupState(signIn: "in", paired: false, askedPhotos: false), .scan) }
    func testPairedButNotAskedMeansAskPhotos() { XCTAssertEqual(setupState(signIn: "in", paired: true, askedPhotos: false), .askPhotos) }
    func testPairedAndAskedMeansTheLibrary() { XCTAssertEqual(setupState(signIn: "in", paired: true, askedPhotos: true), .library) }

    func testThePhonesNameIsItsModel() {
        XCTAssertEqual(phoneName(identifier: "iPhone16,1"), "iPhone 15 Pro")
        XCTAssertEqual(phoneName(identifier: "iPhone99,9"), "iPhone")
    }
}
