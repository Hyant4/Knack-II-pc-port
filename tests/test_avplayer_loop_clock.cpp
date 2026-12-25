// Production frame delivery and clock with a deterministic host clock and synthetic frames.
// The decoder, its threads and the presentation are not executed.
#include <algorithm>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <deque>
#include <optional>
#include <utility>
#include <vector>
using u32 = uint32_t;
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
    Queue<int> m_video_buffers, m_retired_video_buffers, m_video_packets, m_audio_packets;
    u32 m_max_num_video_framebuffers = 13;
    Signal m_video_buffers_cv;
    std::optional<Frame> m_current_video_frame;
    std::optional<TestClock::time_point> m_start_time{TestClock::time_point{}}, m_last_data_time;
    TestClock::time_point m_pause_time{};
    TestClock::duration m_pause_duration{};
    std::optional<int> m_audio_stream_index;
    std::optional<u64> m_last_audio_ts;
    std::atomic_bool m_is_paused = false, m_is_eof = false;
    std::atomic<uint32_t> m_pending_loops = 0;
    u64 m_duration = 0, m_last_video_time = 0;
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

static void test_delivered_buffer_is_kept_for_the_gpu() {
    // A decoder that refills every free buffer at once, for each pool the player accepts.
    for (int pool = 2; pool <= 16; ++pool) {
        AvPlayerSource source;
        source.m_max_num_video_framebuffers = u32(pool);
        source.m_state.mode = AvPlayerAvSyncMode::None;
        std::vector<int> delivered_at(pool, -1000);
        for (int i = 0; i < pool; ++i) source.m_video_buffers.Push(i);
        int decoded = 0, shortest = 1000, deliveries = 0;
        for (int poll = 0; poll < 200; ++poll) {
            while (source.m_video_buffers.Size()) {
                const int buffer = *source.m_video_buffers.Pop();
                shortest = std::min(shortest, deliveries - delivered_at[buffer]);
                source.m_video_frames.Push({.buffer = buffer, .info = {.timestamp = u64(decoded++)}});
            }
            AvPlayerFrameInfoEx info{};
            if (!source.GetVideoData(info)) continue;
            check(info.timestamp == u64(deliveries), "buffers", "frames in order", long(info.timestamp));
            delivered_at[source.m_current_video_frame->buffer] = ++deliveries;
        }
        check(deliveries == 200, "buffers", "playback never stalls", deliveries);
        check(shortest == 1 + std::clamp(pool - 3, 0, 4), "buffers", "deliveries before reuse", shortest);
    }
}

static void test_slow_game_keeps_the_movie_in_time() {
    // Half a second without polls: the movie goes on from the clock, without a burst.
    Player stall;
    stall.AddPass(false);
    stall.Poll(30);
    stall.poll += 30;
    stall.Poll(30);
    const int burst = stall.Between(1000, 1500);
    check(burst >= 14 && burst <= 17, "late", "frames in the half second after a stall", burst);
    // A game at 7.5 fps shows the movie at its own speed, with fewer frames.
    Player slow;
    slow.AddPass(false); slow.AddPass(true);
    for (int i = 0; i < 29; ++i) {
        slow.poll += 7;
        slow.Poll(1);
        const long late = long(slow.source.CurrentTime()) - long(slow.deliveries.back().timestamp);
        check(late <= 100, "late", "delay at 7.5 fps", late);
    }
    // Uneven polls of a 30 fps game lose nothing.
    Player uneven;
    uneven.AddPass(false);
    for (int i = 0; i < 75; ++i) {
        uneven.poll += i % 3 == 0 ? 2 : i % 3 == 1 ? 0 : 1;
        uneven.Poll(1);
    }
    check(uneven.deliveries.size() == FramesPerPass, "late", "frames with uneven polls", long(uneven.deliveries.size()));
}

static void test_ntsc_movie_has_an_even_cadence() {
    // One minute of a 29.97 fps movie, polled at 60 Hz with the jitter seen in the game.
    AvPlayerSource source;
    source.m_duration = 70000;
    TestClock::time = {};
    for (int i = 0; i < 2000; ++i) {
        source.m_video_frames.Push({.buffer = i, .info = {.timestamp = u64(i) * 1001 / 30}});
    }
    int last = 0, uneven = 0, frames = 0;
    unsigned random = 1;
    for (int poll = 1; poll <= 3600; ++poll) {
        random = random * 1103515245u + 12345u;
        const long long jitter = (long long)(random >> 16 & 1023) * 6000 - 3000000; // +-3 ms
        TestClock::time = TestClock::time_point{std::chrono::nanoseconds{poll * 1000000000LL / 60 + jitter}};
        AvPlayerFrameInfoEx info{};
        if (!source.GetVideoData(info)) continue;
        const long early = long(info.timestamp) - long(source.CurrentTime());
        check(early <= 8, "cadence", "milliseconds before its time", early);
        uneven += frames++ && poll - last != 2;
        last = poll;
    }
    check(frames >= 1797 && frames <= 1800, "cadence", "frames in a minute", frames);
    // The drift itself is one poll every 16.7 seconds.
    check(uneven <= 6, "cadence", "frames that did not last two polls", uneven);
}

int main() {
    test_ntsc_movie_has_an_even_cadence();
    test_slow_game_keeps_the_movie_in_time();
    test_delivered_buffer_is_kept_for_the_gpu();
    test_loops();
    test_clock_restarts();
    test_stall_at_the_end_is_not_replayed();
    test_pause_in_the_second_pass();
    test_other_paths_are_unchanged();
    if (!failures) std::puts("PASS");
    return failures != 0;
}
