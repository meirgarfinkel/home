// SPDX-License-Identifier: AGPL-3.0-or-later
@testable import HomePix
import XCTest

final class PhotosTests: XCTestCase {
    func testThePlaceIsTheYearAndTheOriginalName() {
        var utc = Calendar(identifier: .gregorian)
        utc.timeZone = TimeZone(identifier: "UTC")!
        XCTAssertEqual(placeOf(created: Date(timeIntervalSince1970: 1_714_557_600), name: "IMG_0001.HEIC", calendar: utc), "2024/IMG_0001.HEIC")
        XCTAssertEqual(placeOf(created: nil, name: "IMG_0002.MOV", calendar: utc), "Undated/IMG_0002.MOV")
    }

    func testTheTimeSentIsWhenItWasTaken() {
        XCTAssertEqual(sendTime(created: Date(timeIntervalSince1970: 1_714_557_600)), 1_714_557_600)
        XCTAssertEqual(sendTime(created: nil), 0)
    }

    func testWifiOnlyUnlessMobileData() {
        XCTAssertTrue(networkAllowed(satisfied: true, expensive: false, constrained: false, mobileData: false))
        XCTAssertFalse(networkAllowed(satisfied: true, expensive: true, constrained: false, mobileData: false))
        XCTAssertFalse(networkAllowed(satisfied: true, expensive: false, constrained: true, mobileData: false))
        XCTAssertTrue(networkAllowed(satisfied: true, expensive: true, constrained: false, mobileData: true))
        XCTAssertFalse(networkAllowed(satisfied: false, expensive: false, constrained: false, mobileData: true))
    }

    func testTheListIsWhatTheCoreReads() throws {
        let json = listJson([Local(key: "A1/L0/001", path: "2024/IMG_1.HEIC", size: 1000, time: 1_714_557_600)])
        let got = try XCTUnwrap(JSONSerialization.jsonObject(with: Data(json.utf8)) as? [[String: Any]])
        XCTAssertEqual(got.first?["key"] as? String, "A1/L0/001")
        XCTAssertEqual(got.first?["path"] as? String, "2024/IMG_1.HEIC")
        XCTAssertEqual(got.first?["size"] as? Int, 1000)
    }

    func testWordsSayWhatHappened() {
        let now = Date(timeIntervalSince1970: 1_714_557_600)
        XCTAssertEqual(sendingWords(status: nil, problem: nil, inICloud: 0, now: now), ["Nothing sent yet"])
        XCTAssertEqual(sendingWords(status: #"{"sending":true,"left":3,"lastSent":0}"#, problem: "", inICloud: 2, now: now),
                       ["Sending: 3 left", "2 photos are only in iCloud, so not sent"])
    }
}
