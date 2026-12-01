import Testing
import Foundation
import SwiftData
@testable import Kount

@MainActor
@Suite("EventDetailViewModel")
struct EventDetailViewModelTests {
    private func makeVM(_ timestamps: [Date]) throws -> (EventDetailViewModel, TestStack) {
        let stack = try TestStack()
        let event = stack.makeEvent(timestamps: timestamps)
        return (EventDetailViewModel(event: event, modelContext: stack.context), stack)
    }

    @Test("Occurrences are listed newest first, with first and last dates")
    func ordering() throws {
        let (vm, _) = try makeVM([day(-2), day(0), day(-5)])
        #expect(vm.sortedOccurrences.map(\.timestamp) == [day(0), day(-2), day(-5)])
        #expect(vm.totalCount == 3)
        #expect(vm.firstOccurrence == day(-5))
        #expect(vm.lastOccurrence == day(0))
    }

    @Test("An event with no occurrences has empty stats")
    func emptyStats() throws {
        let (vm, _) = try makeVM([])
        #expect(vm.totalCount == 0)
        #expect(vm.firstOccurrence == nil)
        #expect(vm.lastOccurrence == nil)
        #expect(vm.averagePerWeek == 0)
        #expect(vm.currentStreak == 0)
        #expect(vm.longestStreak == 0)
        #expect(vm.barChartData().isEmpty)
        #expect(vm.cumulativeChartData().isEmpty)
    }

    // MARK: - Streaks

    @Test("Current streak counts consecutive days ending today")
    func streakEndingToday() throws {
        let (vm, _) = try makeVM([day(0), day(0), day(-1), day(-2)])
        #expect(vm.currentStreak == 3)
    }

    @Test("Current streak still counts when the last occurrence was yesterday")
    func streakEndingYesterday() throws {
        let (vm, _) = try makeVM([day(-1), day(-2)])
        #expect(vm.currentStreak == 2)
    }

    @Test("Current streak is zero when the last occurrence is older than yesterday")
    func streakBroken() throws {
        let (vm, _) = try makeVM([day(-2), day(-3), day(-4)])
        #expect(vm.currentStreak == 0)
    }

    @Test("Current streak stops at the first gap")
    func streakStopsAtGap() throws {
        let (vm, _) = try makeVM([day(0), day(-1), day(-3), day(-4)])
        #expect(vm.currentStreak == 2)
    }

    @Test("Longest streak finds the longest run anywhere in history")
    func longestStreak() throws {
        let (vm, _) = try makeVM([day(-10), day(-9), day(-8), day(-7), day(-2), day(-1)])
        #expect(vm.longestStreak == 4)
        #expect(vm.currentStreak == 2)
    }

    @Test("A single day is a streak of one")
    func singleDay() throws {
        let (vm, _) = try makeVM([day(0), day(0)])
        #expect(vm.currentStreak == 1)
        #expect(vm.longestStreak == 1)
    }

    // MARK: - Averages

    @Test("Average per week divides by weeks since the first occurrence")
    func averagePerWeek() throws {
        let (vm, _) = try makeVM([day(-14), day(-7), day(-3), day(0)])
        #expect(abs(vm.averagePerWeek - 2.0) < 0.2)
    }

    @Test("Average per week treats less than a week of history as one week")
    func averagePerWeekShortHistory() throws {
        let (vm, _) = try makeVM([day(0), day(0), day(-1)])
        #expect(vm.averagePerWeek == 3)
    }

    // MARK: - Charts

    @Test("Bar chart buckets by week, oldest first")
    func barChartByWeek() throws {
        let calendar = Calendar.current
        // Wednesday and Thursday share a week whether weeks start on Sunday or Monday.
        let wednesday = Fixed.date(2026, 3, 4, calendar: calendar)
        let thursday = Fixed.date(2026, 3, 5, calendar: calendar)
        let earlier = Fixed.date(2026, 2, 11, calendar: calendar)
        let (vm, _) = try makeVM([thursday, earlier, wednesday])
        vm.chartPeriod = .week

        let points = vm.barChartData()

        #expect(points.map(\.count) == [1, 2])
        #expect(points.map(\.label) == [earlier.startOfWeek().weekLabel, wednesday.startOfWeek().weekLabel])
    }

    @Test("Bar chart buckets by month, oldest first")
    func barChartByMonth() throws {
        let calendar = Calendar.current
        let march = [Fixed.date(2026, 3, 4, calendar: calendar), Fixed.date(2026, 3, 28, calendar: calendar)]
        let february = Fixed.date(2026, 2, 11, calendar: calendar)
        let (vm, _) = try makeVM(march + [february])
        vm.chartPeriod = .month

        let points = vm.barChartData()

        #expect(points.map(\.count) == [1, 2])
        #expect(points.map(\.label) == [february.monthLabel, march[0].monthLabel])
    }

    @Test("Cumulative chart counts up in date order")
    func cumulativeChart() throws {
        let (vm, _) = try makeVM([day(-1), day(-3), day(-2)])

        let points = vm.cumulativeChartData()

        #expect(points.map(\.count) == [1, 2, 3])
        #expect(points.map(\.date) == [day(-3), day(-2), day(-1)])
    }

    // MARK: - Editing history

    @Test("Deleting an occurrence removes it from the event and the store")
    func deleteOccurrence() throws {
        let (vm, stack) = try makeVM([day(-1), day(0)])
        let newest = try #require(vm.sortedOccurrences.first)

        vm.deleteOccurrence(newest)

        #expect(vm.totalCount == 1)
        #expect(vm.lastOccurrence == day(-1))
        #expect(try stack.context.fetch(FetchDescriptor<Occurrence>()).count == 1)
    }
}
