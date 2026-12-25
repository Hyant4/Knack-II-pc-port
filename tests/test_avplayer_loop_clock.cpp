// Production frame delivery and clock with a deterministic host clock and synthetic frames.
// The decoder, its threads and the presentation are not executed.
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <optional>
#include <utility>
#include <vector>
using u64 = uint64_t;
struct TestClock {
    using duration = std::chrono::nanoseconds;
    using time_point = std::chrono::time_point<TestClock, duration>;
    static inline time_point time{};
    static time_point now() { return time; }
};
template <class T> struct Queue {
    std::deque<T> data;
    size_t Size() const { return data.size(); }
    const T& Front() const { return data.front(); }
    void Push(T value) { data.push_back(std::move(value)); }
    std::optional<T> Pop() {
        T value = std::move(data.front());
        data.pop_front();
        return value;
    }
};
enum class AvPlayerAvSyncMode { Default, None };
struct State {
    AvPlayerAvSyncMode mode = AvPlayerAvSyncMode::Default;
    AvPlayerAvSyncMode GetSyncMode() { return mode; }
};
struct AvPlayerFrameInfoEx { u64 timestamp = 0; };
struct Frame { int buffer = 0; AvPlayerFrameInfoEx info{}; };
struct Signal { void Notify() {} };
class AvPlayerSource {
public:
    State m_state;
    Queue<Frame> m_video_frames, m_audio_frames;
    Queue<int> m_video_buffers, m_video_packets, m_audio_packets;
    Signal m_video_buffers_cv;
    std::optional<Frame> m_current_video_frame;
    std::optional<TestClock::time_point> m_start_time{TestClock::time_point{}}, m_last_data_time;
    TestClock::time_point m_pause_time{};
    TestClock::duration m_pause_duration{};
    std::optional<int> m_audio_stream_index;
    std::optional<u64> m_last_audio_ts;
    std::atomic_bool m_is_paused = false, m_is_eof = false;
    std::atomic<uint32_t> m_pending_loops = 0;
    u64 m_duration = 0;
    bool IsActive();
    u64 CurrentTime();
    bool GetVideoData(AvPlayerFrameInfoEx&);
};
#include "avplayer_delivery.inc"

static int failures;
static void check(bool pass, const char* scenario, const char* what, long value) {
    if (pass) return;
    std::printf("FAIL %s: %s (%ld)\n", scenario, what, value);
    ++failures;
}

// Two seconds at 30 frames per second, polled once per 60 Hz frame as the game does.
constexpr int FramesPerPass = 60;
constexpr u64 PassMillis = 2000;
struct Delivery { long at_ms; u64 timestamp; };
struct Player {
    AvPlayerSource source;
    std::vector<Delivery> deliveries;
    long poll = 0;
    Player() { TestClock::time = {}; source.m_duration = PassMillis; }
    void AddPass(bool looped) {
        if (looped) ++source.m_pending_loops;
        for (int i = 0; i < FramesPerPass; ++i) {
            source.m_video_frames.Push({.buffer = i, .info = {.timestamp = u64(i) * 1000 / 30}});
        }
    }
    void Poll(int count) {
        for (; count; --count) {
            TestClock::time = TestClock::time_point{std::chrono::nanoseconds{++poll * 1000000000LL / 60}};
            AvPlayerFrameInfoEx info{};
            if (source.GetVideoData(info)) deliveries.push_back({poll * 1000 / 60, info.timestamp});
        }
    }
    int Between(long from_ms, long to_ms) const {
        int count = 0;
        for (const auto& d : deliveries) count += d.at_ms >= from_ms && d.at_ms < to_ms;
        return count;
    }
};

static void test_loops() {
    Player p;
    p.AddPass(false); p.AddPass(true); p.AddPass(true);
    p.Poll(6 * 60);
    for (long second = 0; second < 6; ++second) {
        const int frames = p.Between(second * 1000, (second + 1) * 1000);
        check(frames >= 29 && frames <= 31, "loops", "frames in one second", frames);
    }
    check(p.source.m_pending_loops == 0, "loops", "every restart consumed", p.source.m_pending_loops);
    for (size_t i = FramesPerPass; i < p.deliveries.size(); i += FramesPerPass) {
        const long expected = long(i / FramesPerPass) * long(PassMillis);
        const long start = p.deliveries[i].at_ms;
        check(p.deliveries[i].timestamp == 0, "loops", "pass starts at zero", long(p.deliveries[i].timestamp));
        check(start >= expected && start <= expected + 40, "loops", "pass starts when the last one ends", start);
    }
    check(p.source.CurrentTime() <= PassMillis, "loops", "clock stays inside the pass", long(p.source.CurrentTime()));
}

static void test_clock_restarts() {
    Player p;
    p.AddPass(false); p.AddPass(true);
    p.Poll(3 * 60);
    const long now = long(p.source.CurrentTime());
    check(now >= 950 && now <= 1000, "clock", "one second into the second pass", now);
}

static void test_stall_at_the_end_is_not_replayed() {
    Player p;
    p.AddPass(false); p.AddPass(true);
    p.Poll(2 * 60 - 1);
    p.poll += 30; // The game does not ask for frames for half a second.
    p.Poll(60);
    const int frames = p.Between(2500, 3500);
    check(frames >= 29 && frames <= 32, "stall", "frames in the second after it", frames);
}

static void test_pause_in_the_second_pass() {
    Player p;
    p.AddPass(false); p.AddPass(true);
    p.Poll(60);
    // As AvPlayerSource::Pause and Resume do, once in each pass.
    const auto pause = [&](int polls) {
        p.source.m_pause_time = TestClock::now();
        p.source.m_is_paused = true;
        const size_t before = p.deliveries.size();
        p.Poll(polls);
        check(p.deliveries.size() == before, "pause", "no frame while paused", long(p.deliveries.size() - before));
        p.source.m_pause_duration += TestClock::now() - p.source.m_pause_time;
        p.source.m_is_paused = false;
    };
    pause(30);
    p.Poll(60 + 30);
    pause(30);
    const int before = int(p.deliveries.size());
    p.Poll(60);
    const int frames = int(p.deliveries.size()) - before;
    check(frames >= 29 && frames <= 31, "pause", "frames in the second after it", frames);
}

static void test_other_paths_are_unchanged() {
    // A timestamp going back without a restart is not a loop: the frame is due at once.
    Player glitch;
    glitch.source.m_video_frames.Push({.buffer = 0, .info = {.timestamp = 100}});
    glitch.source.m_video_frames.Push({.buffer = 1, .info = {.timestamp = 0}});
    glitch.source.m_video_frames.Push({.buffer = 2, .info = {.timestamp = 133}});
    glitch.Poll(12);
    check(glitch.deliveries.size() == 3, "glitch", "frames", long(glitch.deliveries.size()));
    // Without synchronization every poll takes a frame.
    Player none;
    none.source.m_state.mode = AvPlayerAvSyncMode::None;
    none.AddPass(false); none.AddPass(true);
    none.Poll(90);
    check(none.deliveries.size() == 90, "none", "frames", long(none.deliveries.size()));
    // A movie that does not loop ends with its last frame.
    Player once;
    once.AddPass(false);
    once.Poll(4 * 60);
    check(once.deliveries.size() == FramesPerPass, "once", "frames", long(once.deliveries.size()));
    check(once.source.CurrentTime() == PassMillis, "once", "final time", long(once.source.CurrentTime()));
}

int main() {
    test_loops();
    test_clock_restarts();
    test_stall_at_the_end_is_not_replayed();
    test_pause_in_the_second_pass();
    test_other_paths_are_unchanged();
    if (!failures) std::puts("PASS");
    return failures != 0;
}
