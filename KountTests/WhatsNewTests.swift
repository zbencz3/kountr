import Testing
import Foundation
@testable import Kount

@Suite("What's New")
struct WhatsNewTests {
    private func data(_ json: String) -> Data { Data(json.utf8) }

    private func entry(_ date: String, _ title: String, detail: String = "Something changed.") -> String {
        #"{"date": "\#(date)", "title": "\#(title)", "detail": "\#(detail)"}"#
    }

    /// Entries given one JSON object each, read and checked as a list in that order.
    private func list(_ objects: String...) throws -> [WhatsNewEntry] {
        try WhatsNew.checked(objects.map { try WhatsNew.entry(from: data($0)) })
    }

    // MARK: The files that ship

    @Test("The bundled files are valid and not empty")
    func bundledFileIsValid() throws {
        let entries = try WhatsNew.entries(fromFiles: WhatsNew.files())
        #expect(!entries.isEmpty)
        #expect(WhatsNew.bundled() == entries)
    }

    @Test("The old single file is gone: an entry added to it would never be shown")
    func noSingleFile() {
        #expect(Bundle.main.url(forResource: "WhatsNew", withExtension: "json") == nil)
        #expect(WhatsNew.fileName("WhatsNew.json") == nil)
    }

    @Test("Every bundled file holds one entry and is named after it")
    func bundledFilesAreNamedAfterTheirEntries() throws {
        let files = WhatsNew.files()
        #expect(files.count == WhatsNew.bundled().count)
        for (name, data) in files {
            let entry = try WhatsNew.entry(from: data, named: name)
            let expected = entry.issue.map { "\(entry.date)-issue-\($0).json" }
            #expect(expected == nil || expected == name, "\(name) holds the entry for issue \(entry.issue ?? 0)")
            #expect(name.hasPrefix(entry.date + "-"))
        }
    }

    @Test("The bundled entries are shown newest first, issues before the rest on the same day")
    func bundledOrder() throws {
        let entries = WhatsNew.bundled()
        let days = try entries.map { try #require($0.day) }
        #expect(days == days.sorted(by: >))
        // The first four entries, as they were listed before each got its own file.
        #expect(entries.suffix(4).map(\.title) == ["Correct app name on the small widget", "Clearer empty main screen",
                                                   "What's New", "Built by the release pipeline"])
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
        let weekly = #"{"date": "2026-12-02", "title": "Weekly chart", "detail": "A chart per week.", "issue": 12}"#
        let entries = try list(weekly, entry("2026-12-01", "Older"))
        #expect(entries.map(\.title) == ["Weekly chart", "Older"])
        #expect(entries[0].issue == 12)
        #expect(entries[1].issue == nil)
        #expect(entries[0].id != entries[1].id)
    }

    @Test("An empty list is valid")
    func emptyList() throws {
        #expect(try WhatsNew.checked([]).isEmpty)
        #expect(try WhatsNew.entries(fromFiles: [:]).isEmpty)
    }

    @Test("Text that is not one entry is unreadable")
    func unreadable() {
        // A list of entries is among them: a file holds one entry, not several.
        for json in ["", "{}", #"{"title": "No date", "detail": "x"}"#, "[1, 2]", "[\(entry("2026-12-01", "In a list"))]"] {
            #expect { try WhatsNew.entry(from: data(json)) } throws: { error in
                if case WhatsNew.Problem.unreadable = error { return true }
                return false
            }
        }
    }

    @Test("A date that is not a real calendar day is refused", arguments: ["2026-02-30", "2026-13-01", "01/12/2026", "2026-12-1", "yesterday", ""])
    func badDate(date: String) {
        #expect(throws: WhatsNew.Problem.badDate(title: "Entry", date: date)) {
            try WhatsNew.entry(from: data(entry(date, "Entry")))
        }
    }

    @Test("Blank titles and details are refused")
    func emptyText() {
        #expect(throws: WhatsNew.Problem.emptyText(date: "2026-12-01")) {
            try WhatsNew.entry(from: data(entry("2026-12-01", "   ")))
        }
        #expect(throws: WhatsNew.Problem.emptyText(date: "2026-12-01")) {
            try WhatsNew.entry(from: data(entry("2026-12-01", "Title", detail: "")))
        }
    }

    @Test("Text at the length limit passes and one character more is refused")
    func lengthLimits() throws {
        let title = String(repeating: "t", count: WhatsNew.maxTitleLength)
        let detail = String(repeating: "d", count: WhatsNew.maxDetailLength)
        #expect(try list(entry("2026-12-01", title, detail: detail)).count == 1)
        #expect(throws: WhatsNew.Problem.tooLong(title: title + "t")) {
            try WhatsNew.entry(from: data(entry("2026-12-01", title + "t")))
        }
        #expect(throws: WhatsNew.Problem.tooLong(title: "Title")) {
            try WhatsNew.entry(from: data(entry("2026-12-01", "Title", detail: detail + "d")))
        }
    }

    @Test("The same title on the same day twice is refused")
    func duplicate() {
        #expect(throws: WhatsNew.Problem.duplicate(title: "Same")) {
            try list(entry("2026-12-01", "Same"), entry("2026-12-01", "Same"))
        }
    }

    @Test("Entries must be newest first; the same day twice is fine")
    func order() throws {
        #expect(throws: WhatsNew.Problem.notNewestFirst(title: "Newer")) {
            try list(entry("2026-12-01", "Older"), entry("2026-12-02", "Newer"))
        }
        #expect(try list(entry("2026-12-02", "A"), entry("2026-12-02", "B"), entry("2026-12-01", "C")).count == 3)
    }

    // MARK: One file per entry

    @Test("A file is named after its day and its issue, or a short slug", arguments: [
        ("2026-12-02-issue-35.json", "2026-12-02", 35), ("2026-12-02-issue-7.json", "2026-12-02", 7),
        ("2026-12-01-whats-new.json", "2026-12-01", nil), ("2026-12-01-ios27.json", "2026-12-01", nil),
    ] as [(String, String, Int?)])
    func fileNames(name: String, date: String, issue: Int?) {
        #expect(WhatsNew.fileName(name) == WhatsNew.FileName(date: date, issue: issue))
    }

    @Test("Any other name is not an entry file", arguments: [
        "WhatsNew.json", "2026-12-02.json", "2026-12-02-.json", "2026-12-02-issue-.json", "2026-12-02-issue-035.json",
        "2026-12-02-issue-abc.json", "2026-12-02-issue-35-again.json", "2026-12-02-Whats-New.json", "2026-12-02-whats_new.json",
        "2026-12-02--double.json", "2026-12-02-trailing-.json", "2026-12-02-ab.json", "2026-02-30-leap.json",
        "26-12-02-short.json", "2026-12-02-issue-35.txt", "2026-12-02-issue-35", "2026-12-02-" + String(repeating: "a", count: 41) + ".json",
    ])
    func otherNames(name: String) {
        #expect(WhatsNew.fileName(name) == nil)
        #expect(throws: WhatsNew.Problem.badFileName(name)) {
            try WhatsNew.entry(from: data(entry("2026-12-02", "Entry")), named: name)
        }
    }

    @Test("A file whose name and entry disagree is refused")
    func nameDisagrees() throws {
        let fromIssue = #"{"date": "2026-12-02", "title": "Entry", "detail": "x", "issue": 35}"#
        #expect(try WhatsNew.entry(from: data(fromIssue), named: "2026-12-02-issue-35.json").issue == 35)
        for name in ["2026-12-02-issue-36.json", "2026-12-01-issue-35.json", "2026-12-02-some-slug.json"] {
            #expect(throws: WhatsNew.Problem.nameDisagrees(file: name)) {
                try WhatsNew.entry(from: data(fromIssue), named: name)
            }
        }
        // An entry without an issue cannot sit in a file named after one.
        #expect(throws: WhatsNew.Problem.nameDisagrees(file: "2026-12-02-issue-35.json")) {
            try WhatsNew.entry(from: data(entry("2026-12-02", "Entry")), named: "2026-12-02-issue-35.json")
        }
    }

    @Test("Files are shown newest first; on one day issues first, the higher number first, then the rest by name")
    func orderOfFiles() throws {
        func issue(_ number: Int, _ date: String) -> Data {
            data(#"{"date": "\#(date)", "title": "Issue \#(number)", "detail": "x", "issue": \#(number)}"#)
        }
        let files: [String: Data] = [
            "2026-12-01-older.json": data(entry("2026-12-01", "Older")),
            "2026-12-02-issue-9.json": issue(9, "2026-12-02"),
            "2026-12-02-issue-35.json": issue(35, "2026-12-02"),
            "2026-12-02-alpha.json": data(entry("2026-12-02", "Alpha")),
            "2026-12-02-zulu.json": data(entry("2026-12-02", "Zulu")),
            "2026-12-03-issue-2.json": issue(2, "2026-12-03"),
        ]
        let titles = try WhatsNew.entries(fromFiles: files).map(\.title)
        #expect(titles == ["Issue 2", "Issue 35", "Issue 9", "Zulu", "Alpha", "Older"])
    }

    @Test("One bad file fails the whole set, and two files cannot carry the same entry")
    func badFileInASet() {
        let good = data(entry("2026-12-02", "Good"))
        #expect(throws: WhatsNew.Problem.badFileName("notes.json")) {
            try WhatsNew.entries(fromFiles: ["2026-12-02-good.json": good, "notes.json": good])
        }
        #expect(throws: WhatsNew.Problem.duplicate(title: "Good")) {
            try WhatsNew.entries(fromFiles: ["2026-12-02-good.json": good, "2026-12-02-good-again.json": good])
        }
    }

    // MARK: Showing entries

    @Test("The date is shown in the user's language and does not shift with the time zone")
    func displayDate() throws {
        let entry = try #require(try list(entry("2026-12-01", "Entry")).first)
        #expect(WhatsNew.displayDate(entry, locale: Locale(identifier: "en_US")) == "December 1, 2026")
        #expect(WhatsNew.displayDate(entry, locale: Locale(identifier: "hu_HU")).contains("december 1"))
    }

    @Test("A bundle with no entry files gives an empty list instead of a crash")
    func missingFile() {
        #expect(WhatsNew.bundled(in: Bundle(for: BundleMarker.self)).isEmpty)
    }
}

private final class BundleMarker {}
