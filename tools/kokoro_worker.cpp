// kokoro_worker: keeps the Kokoro voice model loaded and turns phoneme strings into speech for the interview room.
//
//   kokoro_worker MODEL_DIR THREADS
//
// After loading, it writes the sample rate as a 4-byte little-endian integer to stdout. Then, for every request line
// on stdin, "<speaker id> <speed> <phonemes in UTF-8>", it writes a 4-byte little-endian byte count followed by that
// many bytes of 16-bit mono PCM. Errors go to stderr; a failed request returns 0 bytes.
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "sherpa-onnx/c-api/c-api.h"

namespace {

std::vector<int32_t> Utf8ToCodepoints(const std::string& s) {
  std::vector<int32_t> out;
  for (size_t i = 0; i < s.size();) {
    const auto c = static_cast<unsigned char>(s[i]);
    int len = c < 0x80 ? 1 : (c >> 5) == 0x6 ? 2 : (c >> 4) == 0xE ? 3 : (c >> 3) == 0x1E ? 4 : 0;
    if (len == 0 || i + len > s.size()) {  // invalid byte: skip it
      ++i;
      continue;
    }
    int32_t cp = len == 1 ? c : (c & (0xFF >> (len + 1)));
    for (int k = 1; k < len; ++k) cp = (cp << 6) | (static_cast<unsigned char>(s[i + k]) & 0x3F);
    out.push_back(cp);
    i += len;
  }
  return out;
}

void WriteU32(uint32_t v) {
  const unsigned char b[4] = {static_cast<unsigned char>(v), static_cast<unsigned char>(v >> 8),
                              static_cast<unsigned char>(v >> 16), static_cast<unsigned char>(v >> 24)};
  std::fwrite(b, 1, 4, stdout);
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::fprintf(stderr, "usage: %s MODEL_DIR THREADS\n", argv[0]);
    return 2;
  }
  const std::string dir = argv[1];
  const std::string model = dir + "/model.onnx", voices = dir + "/voices.bin", tokens = dir + "/tokens.txt",
                    lexicon = dir + "/lexicon-us-en.txt";
  SherpaOnnxOfflineTtsConfig config;
  std::memset(&config, 0, sizeof(config));
  config.model.kokoro.model = model.c_str();
  config.model.kokoro.voices = voices.c_str();
  config.model.kokoro.tokens = tokens.c_str();
  config.model.kokoro.lexicon = lexicon.c_str();
  config.model.kokoro.length_scale = 1.0f;
  config.model.num_threads = std::max(1, std::atoi(argv[2]));
  config.model.provider = "cpu";
  config.max_num_sentences = 1;
  const SherpaOnnxOfflineTts* tts = SherpaOnnxCreateOfflineTts(&config);
  if (!tts) {
    std::fprintf(stderr, "kokoro_worker: could not load the model from %s\n", dir.c_str());
    return 1;
  }
  WriteU32(static_cast<uint32_t>(SherpaOnnxOfflineTtsSampleRate(tts)));
  std::fflush(stdout);

  std::string line;
  std::vector<int16_t> pcm;
  while (std::getline(std::cin, line)) {
    std::istringstream in(line);
    int sid = 0;
    float speed = 1.0f;
    in >> sid >> speed;
    std::string phonemes;
    std::getline(in, phonemes);
    if (!phonemes.empty() && phonemes[0] == ' ') phonemes.erase(0, 1);
    std::vector<int32_t> cps = Utf8ToCodepoints(phonemes);
    if (cps.empty()) {
      WriteU32(0);
      std::fflush(stdout);
      continue;
    }
    int32_t n_cps = static_cast<int32_t>(cps.size());
    SherpaOnnxGenerationConfig gen;
    std::memset(&gen, 0, sizeof(gen));
    gen.sid = sid;
    gen.speed = speed > 0 ? speed : 1.0f;
    gen.silence_scale = 0.2f;
    gen.phoneme_codepoints = cps.data();
    gen.phoneme_codepoints_lens = &n_cps;
    gen.phoneme_codepoints_num_sentences = 1;
    const SherpaOnnxGeneratedAudio* audio = SherpaOnnxOfflineTtsGenerateWithConfig(tts, " ", &gen, nullptr, nullptr);
    if (!audio || audio->n <= 0) {
      std::fprintf(stderr, "kokoro_worker: no audio for: %s\n", phonemes.c_str());
      if (audio) SherpaOnnxDestroyOfflineTtsGeneratedAudio(audio);
      WriteU32(0);
      std::fflush(stdout);
      continue;
    }
    pcm.resize(audio->n);
    for (int32_t i = 0; i < audio->n; ++i) {
      const float s = std::fmax(-1.0f, std::fmin(1.0f, audio->samples[i]));
      pcm[i] = static_cast<int16_t>(std::lrint(s * 32767.0f));
    }
    SherpaOnnxDestroyOfflineTtsGeneratedAudio(audio);
    WriteU32(static_cast<uint32_t>(pcm.size() * sizeof(int16_t)));
    std::fwrite(pcm.data(), sizeof(int16_t), pcm.size(), stdout);
    std::fflush(stdout);
  }
  SherpaOnnxDestroyOfflineTts(tts);
  return 0;
}
