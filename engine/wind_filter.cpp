// Streaming stereo spectral attenuator. I/O: interleaved f32le, 48 kHz.
// One real-valued envelope for both channels preserves their relative phase.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <cstdio>
#include <cstdint>

namespace {
constexpr int N = 2048, H = N / 4;
constexpr double pi = 3.14159265358979323846, rate = 48000.;
using Complex = std::complex<double>;
using Spectrum = std::array<Complex, N>;
using Stereo = std::array<float, 2>;
std::array<Complex, N/2> twiddle;
std::array<double, N> window;

void fft(Spectrum &a, bool inverse) {
    for (int i=1, j=0; i<N; ++i) {
        int bit=N/2;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) std::swap(a[i],a[j]);
    }
    for (int half=1; half<N; half*=2) {
        for (int i=0; i<N; i+=2*half) {
            for (int j=0; j<half; ++j) {
                auto w = twiddle[j*(N/(2*half))];
                auto a0 = a[i+j], a1 = a[i+j+half]*(inverse ? std::conj(w) : w);
                a[i+j] = a0+a1;
                a[i+j+half] = a0-a1;
            }
        }
    }
}

double ramp(double x, double a, double b) {
    double y=std::clamp((x-a)/(b-a),0.,1.);
    return y*y*(3.-2.*y);
}

struct Detector {
    double rumble=0, gust=0, peak=0;
    int active=0, strong=0;
    void apply(Spectrum &s) {
        // L+iR packs two real inputs. Summing each pair of mirrored bins
        // cancels cross terms without ever downmixing anti-phase wind.
        double power[150]{};
        for (int k=1; k<150; ++k)
            power[k]=(std::norm(s[k])+std::norm(s[N-k]))/(N*double(N));
        auto db=[&](int a,int b) {
            double sum=1e-13;
            for (int k=a;k<=b;++k) sum+=power[k];
            return 10*std::log10(sum);
        };
        double bass=db(1,4), low=db(1,2), body=db(5,10), mids=db(21,149);
        // Require sub-70 Hz support, reject narrow voiced fundamentals
        // and isolated sinusoids. Absolute thresholds keep quiet takes dry.
        double broad=0;
        for(int k=1;k<=4;++k) {
            double others=0;
            for(int j=1;j<=4;++j) if (std::abs(k-j)>1) others+=power[j];
            broad=std::max(broad,std::min(power[k],others));
        }
        double texture=ramp(10*std::log10(broad+1e-13)-bass,-23,-10);
        double evidence=ramp(low,-47,-31)*ramp(bass-mids,-12,6)*texture;
        double heavy=ramp(bass,-36,-24)*ramp(low,-40,-27)*texture
                   *std::max(ramp(bass-mids,-11,4),ramp(bass,-28,-19));
        // A quick rise follows buffeting. A longer release prevents
        // consonants or a single quiet window from pumping the bass.
        auto smooth=[](double x,double prev) {
            return prev+(x-prev)*(x>prev ? .78 : .067);
        };
        rumble=smooth(std::max(evidence, heavy),rumble);
        gust=smooth(heavy*ramp(body,-49,-31),gust);
        if (rumble>.16) ++active;
        if (gust>.45) ++strong;
        peak=std::max(peak,rumble);
        for(int k=0;k<=26;++k) {
            double f=k*rate/N;
            double cut=rumble*(25*(1-ramp(f,55,163))+5*(1-ramp(f,105,209)))
                      +gust*(12*(1-ramp(f,168,304))+6*(1-ramp(f,275,595)));
            // A local spectral peak with much weaker neighbours is likely
            // voiced. Keep more of it than the surrounding broadband noise.
            if(k>=5 && k<23) {
                double prominence=power[k]/(1e-13+.5*(power[k-2]+power[k+2]));
                cut*=1-.52*ramp(prominence,4,16)*ramp(mids,-46,-27);
            }
            double gain=std::pow(10.,-cut/20.);
            s[k]*=gain;
            if(k) s[N-k]*=gain;
        }
    }
};
}

int main() {
    for(int i=0;i<N;++i) window[i]=std::sin(pi*(i+.5)/N);
    for(int i=0;i<N/2;++i) twiddle[i]=std::polar(1.,-2*pi*i/N);
    Detector detector;
    std::array<Stereo,N> input{};
    Spectrum mix{}, frame{};
    int64_t received=0, sent=0;
    for(int64_t start=H-N;;start+=H) {
        std::move(input.begin()+H,input.end(),input.begin());
        size_t count=std::fread(input.data()+N-H,sizeof(Stereo),H,stdin);
        if(std::ferror(stdin)) return 2;
        if(!received && count && count<H) {
            // Too short for even one hop. Zero padding would look like a gust.
            if(std::fwrite(input.data()+N-H,sizeof(Stereo),count,stdout)!=count) return 3;
            sent=received=count;
            break;
        }
        received+=count;
        if(start>=received) break;
        std::fill(input.begin()+N-H+count,input.end(),Stereo{});
        for(int i=0;i<N;++i)
            frame[i]=Complex(input[i][0],input[i][1])*window[i];
        fft(frame,false);
        detector.apply(frame);
        fft(frame,true);
        // Four overlaps of the squared sine sum to two. Drop only the
        // leading/trailing padding, including for clips shorter than H.
        for(int i=0;i<N;++i) mix[i]+=frame[i]*(window[i]/(2*N));
        if(start>=0) {
            Stereo chunk[H];
            int n=int(std::min<int64_t>(H,received-start));
            for(int i=0;i<n;++i)
                chunk[i]={float(mix[i].real()),float(mix[i].imag())};
            if(std::fwrite(chunk,sizeof(Stereo),n,stdout)!=size_t(n)) return 3;
            sent+=n;
        }
        std::move(mix.begin()+H,mix.end(),mix.begin());
        std::fill(mix.end()-H,mix.end(),Complex{});
    }
    if(sent!=received || !sent) return 4;
    std::fprintf(stderr,"{\"samples\":%lld,\"active_seconds\":%.3f,\"strong_seconds\":%.3f,\"peak\":%.3f}\n",
        (long long)sent,std::min(double(sent),detector.active*double(H))/rate,
        std::min(double(sent),detector.strong*double(H))/rate,detector.peak);
}
