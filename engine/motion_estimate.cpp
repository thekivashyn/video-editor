// Track camera motion on a small luma proxy. Coordinates are relative to frame centre.
// stdin: 8 bit gray frames. stdout: translation, angle, support and error per pair.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace std;

struct Image {
    int w,h;
    vector<unsigned char> data;
    Image(int w,int h):w(w),h(h),data(w*h) {}
    Image half() const {
        Image out(w/2,h/2);
        for(int y=0;y<out.h;y++) for(int x=0;x<out.w;x++){
            int p=y*2*w+x*2;
            out.data[y*out.w+x]=(data[p]+data[p+1]+data[p+w]+data[p+w+1]+2)/4;
        }
        return out;
    }
};

struct Flow { double x,y,u,v; };
struct Model {
    double tx=0,ty=0,r=0,z=0;
    double error(const Flow& p) const {
        double a=p.u-(tx+p.x*z-p.y*r), b=p.v-(ty+p.x*r+p.y*z);
        return a*a+b*b;
    }
};

// Squared gradients reject patches on the sky or on single, ambiguous edges.
static double corner(const Image& a,int x,int y) {
    double xx=0,yy=0,xy=0;
    for(int j=-4;j<=4;j+=2) for(int i=-4;i<=4;i+=2) {
        auto p=&a.data[(y+j)*a.w+x+i];
        int gx=p[1]-p[-1], gy=p[a.w]-p[-a.w];
        xx+=gx*gx; yy+=gy*gy; xy+=gx*gy;
    }
    return (xx*yy-xy*xy)/(xx+yy+1);
}

static int sad(const Image& a,const Image& b,int x,int y,int u,int v) {
    if(x+u<4||x+u>=a.w-4||y+v<4||y+v>=a.h-4) return 1000000;
    int total=0;
    for(int j=-4;j<=4;j++){
        auto p=&a.data[(y+j)*a.w+x-4];
        auto q=&b.data[(y+j+v)*a.w+x-4+u];
        for(int i=0;i<9;i++) total+=abs(p[i]-q[i]);
    }
    return total;
}

static double subpixel(int left,int mid,int right) {
    if(left>=1000000 || right>=1000000 || left+right<=2*mid) return 0;
    return clamp(.5*(left-right)/(left+right-2*mid),-.5,.5);
}

static vector<Flow> track(const vector<Image>& a,const vector<Image>& b) {
    vector<Flow> out;
    int w=a[0].w,h=a[0].h, step=max(16,min(w,h)/9);
    for(int cy=step/2;cy<h;cy+=step) for(int cx=step/2;cx<w;cx+=step) {
        int x=0,y=0;
        double best=300;
        for(int j=max(19,cy-step/3);j<=min(h-20,cy+step/3);j+=4)
            for(int i=max(19,cx-step/3);i<=min(w-20,cx+step/3);i+=4) {
                double score=corner(a[0],i,j);
                if(score>best){ best=score; x=i; y=j; }
            }
        if(!x) continue;
        int u=0,v=0,cost=0;
        for(int k=2;k>=0;--k) {
            int r=k==2?6:2, ox=u*2, oy=v*2;
            cost=1000000;
            for(int j=oy-r;j<=oy+r;j++) for(int i=ox-r;i<=ox+r;i++){
                int e=sad(a[k],b[k],x>>k,y>>k,i,j);
                if(e<cost){cost=e;u=i;v=j;}
            }
        }
        if(cost>2100) continue;
        auto err=[&](int i,int j){return sad(a[0],b[0],x,y,i,j);};
        out.push_back({x-w*.5,y-h*.5,u+subpixel(err(u-1,v),cost,err(u+1,v)),
                                      v+subpixel(err(u,v-1),cost,err(u,v+1))});
    }
    return out;
}

// Fit similarity with robust consensus so one walker does not steer the camera.
// Scale is estimated as a nuisance parameter, never applied frame by frame.
static void estimate(const vector<Flow>& f, int side){
    Model model;
    int n=int(f.size());
    double best=-1, limit=side*.009;
    auto score=[&](Model m){
        if(abs(m.r)>.085||abs(m.z)>.08) return;
        double support=0;
        for(auto& p:f) support+=max(0.,1-m.error(p)/(limit*limit));
        if(support>best){best=support;model=m;}
    };
    for(int i=0;i<n;i+=max(1,n/24)) {
        auto a=f[i];
        score({a.u,a.v,0,0});
        for(int j=i+1;j<n;j+=max(1,n/20)){
            auto b=f[j];
            double x=b.x-a.x,y=b.y-a.y,d=x*x+y*y;
            if(d<side*side*.0625) continue;
            double z=((b.u-a.u)*x+(b.v-a.v)*y)/d;
            double r=((b.v-a.v)*x-(b.u-a.u)*y)/d;
            score({a.u-a.x*z+a.y*r,a.v-a.y*z-a.x*r,r,z});
        }
    }
    for(int pass=0;pass<3;pass++){
        double k=0,x=0,y=0,u=0,v=0,d=0,rot=0,zoom=0;
        for(auto& p:f) {
            double w=max(0.,1-model.error(p)/(limit*limit*1.6));
            k+=w;x+=w*p.x;y+=w*p.y;u+=w*p.u;v+=w*p.v;
            d+=w*(p.x*p.x+p.y*p.y);
            rot+=w*(p.x*p.v-p.y*p.u); zoom+=w*(p.x*p.u+p.y*p.v);
        }
        if(k<5) break;
        d-=(x*x+y*y)/k;
        if(d<1) break;
        double r=(rot-(x*v-y*u)/k)/d, z=(zoom-(x*u+y*v)/k)/d;
        model={(u-x*z+y*r)/k,(v-y*z-x*r)/k,r,z};
    }
    int count=0;double err=0;
    for(auto& p:f)if(model.error(p)<limit*limit){count++;err+=model.error(p);}
    printf("%.6f %.6f %.8f %d %d %.4f\n",model.tx,model.ty,model.r,count,n,sqrt(err/max(1,count)));
}

int main(int argc,char** argv){
    if(argc!=3) return 1;
    int w=atoi(argv[1]),h=atoi(argv[2]);
    if(min(w,h)<64||max(w,h)>2048) return 1;
    vector<Image> prev;
    for(;;) {
        vector<Image> frame;
        frame.emplace_back(w,h);
        int read=fread(frame[0].data.data(),1,w*h,stdin);
        if(!read) return ferror(stdin)?2:0;
        if(read!=w*h) return 2;
        for(int k=0;k<2;k++) frame.push_back(frame[k].half());
        if(!prev.empty()) estimate(track(prev,frame),min(w,h));
        prev.swap(frame);
    }
}
