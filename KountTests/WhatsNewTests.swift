import Testing
import Foundation
@testable import Kount

@Suite("What's New")
struct WhatsNewTests {
    private func data(_ json: String) -> Data { Data(json.utf8) }

    private func entry(_ date: String, _ title: String, detail: String = "Something changed.") -> String {
        #"{"date": "\#(date)", "title": "\#(title)", "detail": "\#(detail)"}"#
    }

    // MARK: The file that ships

    @Test("The bundled file is valid and not empty")
    func bundledFileIsValid() throws {
        let url = try #require(Bundle.main.url(forResource: "WhatsNew", withExtension: "json"))
        let entries = try WhatsNew.entries(from: Data(contentsOf: url))
        #expect(!entries.isEmpty)
        #expect(WhatsNew.bundled() == entries)
    }

    @Test("No bundled entry is dated in the future")
    func bundledEntriesAreNotInTheFuture() throws {
        let tomorrow = Date().addingTimeInterval(36 * 3600)
        for entry in WhatsNew.bundled() {
            let day = try #require(entry.day)
            #expect(day < tomorrow, "\(entry.title) is dated \(entry.date)")
        }
    }

    // MARK: Reading entries

    @Test("Entries decode with and without an issue number")
    func decodes() throws {
        let json = #"[{"date": "2026-12-02", "title": "Weekly chart", "detail": "A chart per week.", "issue": 12}, \#(entry("2026-12-01", "Older"))]"#
        let entries = try WhatsNew.entries(from: data(json))
        #expect(entries.map(\.title) == ["Weekly chart", "Older"])
        #expect(entries[0].issue == 12)
        #expect(entries[1].issue == nil)
        #expect(entries[0].id != entries[1].id)
    }

    @Test("An empty list is valid")
    func emptyList() throws {
        #expect(try WhatsNew.entries(from: data("[]")).isEmpty)
    }

    @Test("Text that is not a list of entries is unreadable")
    func unreadable() {
        for json in ["", "{}", #"[{"title": "No date", "detail": "x"}]"#, "[1, 2]"] {
            #expect { try WhatsNew.entries(from: data(json)) } throws: { error in
                if case WhatsNew.Problem.unreadable = error { return true }
                return false
            }
        }
    }

    @Test("A date that is not a real calendar day is refused", arguments: ["2026-02-30", "2026-13-01", "01/12/2026", "2026-12-1", "yesterday", ""])
    func badDate(date: String) {
        #expect(throws: WhatsNew.Problem.badDate(title: "Entry", date: date)) {
            try WhatsNew.entries(from: data("[\(entry(date, "Entry"))]"))
        }
    }

    @Test("Blank titles and details are refused")
    func emptyText() {
        #expect(throws: WhatsNew.Problem.emptyText(date: "2026-12-01")) {
            try WhatsNew.entries(from: data("[\(entry("2026-12-01", "   "))]"))
        }
        #expect(throws: WhatsNew.Problem.emptyText(date: "2026-12-01")) {
            try WhatsNew.entries(from: data("[\(entry("2026-12-01", "Title", detail: ""))]"))
        }
    }

    @Test("Text at the length limit passes and one character more is refused")
    func lengthLimits() throws {
        let title = String(repeating: "t", count: WhatsNew.maxTitleLength)
        let detail = String(repeating: "d", count: WhatsNew.maxDetailLength)
        #expect(try WhatsNew.entries(from: data("[\(entry("2026-12-01", title, detail: detail))]")).count == 1)
        #expect(throws: WhatsNew.Problem.tooLong(title: title + "t")) {
            try WhatsNew.entries(from: data("[\(entry("2026-12-01", title + "t"))]"))
        }
        #expect(throws: WhatsNew.Problem.tooLong(title: "Title")) {
            try WhatsNew.entries(from: data("[\(entry("2026-12-01", "Title", detail: detail + "d"))]"))
        }
    }

    @Test("The same title on the same day twice is refused")
    func duplicate() {
        #expect(throws: WhatsNew.Problem.duplicate(title: "Same")) {
            try WhatsNew.entries(from: data("[\(entry("2026-12-01", "Same")), \(entry("2026-12-01", "Same"))]"))
        }
    }

    @Test("Entries must be newest first; the same day twice is fine")
    func order() throws {
        #expect(throws: WhatsNew.Problem.notNewestFirst(title: "Newer")) {
            try WhatsNew.entries(from: data("[\(entry("2026-12-01", "Older")), \(entry("2026-12-02", "Newer"))]"))
        }
        let sameDay = "[\(entry("2026-12-02", "A")), \(entry("2026-12-02", "B")), \(entry("2026-12-01", "C"))]"
        #expect(try WhatsNew.entries(from: data(sameDay)).count == 3)
    }

    // MARK: Showing entries

    @Test("The date is shown in the user's language and does not shift with the time zone")
    func displayDate() throws {
        let entry = try #require(try WhatsNew.entries(from: data("[\(entry("2026-12-01", "Entry"))]")).first)
        #expect(WhatsNew.displayDate(entry, locale: Locale(identifier: "en_US")) == "December 1, 2026")
        #expect(WhatsNew.displayDate(entry, locale: Locale(identifier: "hu_HU")).contains("december 1"))
    }

    @Test("A missing file gives an empty list instead of a crash")
    func missingFile() {
        #expect(WhatsNew.bundled(in: Bundle(for: BundleMarker.self)).isEmpty)
    }
}

private final class BundleMarker {}
