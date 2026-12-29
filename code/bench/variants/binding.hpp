#pragma once
#include "../coding.hpp"
#include <unordered_map>
#include <string>
#include <tuple>
#include <cmath>
#include <numeric>
#include <functional>
#include <queue>
#include <map>
namespace logs::binding {
using Int=int64_t;
constexpr u64 maxval=1000000000000000000ull;
constexpr unsigned maximum=48,space=maximum+24;
constexpr u32 missing=~u32(0);
constexpr u8 type_x=104,type_z=105;
inline bool digit(u8 x){return u8(x-'0')<10;}
inline bool alpha(u8 x){return (x|32)>='a'&&(x|32)<='z';}
inline u64 fold(Int z){return z>=0?2*u64(z):2*u64(-z)-1;}
inline Int unfold(u64 z){return (z&1)?-Int((z>>1)+1):Int(z>>1);}
struct Column {
    std::vector<u32> row;
    std::vector<u64> values;
    std::vector<u8> widths;
    void add(u32 t,u64 x,u8 digits){
        row.push_back(t);values.push_back(x);widths.push_back(digits);
    }
    size_t size()const{return row.size();}
};
// A literal byte string with embedded descriptions of lossless composite
// number fields. The same automaton applies to every input.
struct Bundle {
    unsigned count=0;
    size_t end=0;
    std::array<u8,8> widths{},seps{};
    std::array<u64,8> item{};
    u8 convention=0;
    static u64 base(unsigned n){
        static constexpr auto powers=[](){std::array<u64,19> a{1};for(unsigned i=1;i<19;i++)a[i]=a[i-1]*10;return a;}();
        require(n&&n<19,"decimal base");return powers[n];
    }
    static bool separator(u8 c){return c=='.'||c==':'||c=='/'||c=='-'||c==','||c=='_';}
    static u64 radix(unsigned k,u8 mode,u8 width){
        if(mode==2)return 256;
        if(mode==1&&k<3)return 60;
        return base(width);
    }
    // Recognize a presentation, not a locale or a named source. Fractional
    // seconds are optional and every separator and width is explicit.
    bool clock_at(View v,size_t at,unsigned mode){
        if(!mode||at+8>v.size()||!digit(v[at])||!digit(v[at+1]))return false;
        u8 join=v[at+2];
        if(join!=':'&&!(mode>=2&&join=='.')&&!(mode>=3&&join=='-'))return false;
        if(join!=v[at+5]||!digit(v[at+3])||!digit(v[at+4])||!digit(v[at+6])||!digit(v[at+7]))return false;
        if(v[at+3]>'5'||v[at+6]>'5'||(at+8<v.size()&&digit(v[at+8])))return false;
        unsigned hour=10*(v[at]-'0')+v[at+1]-'0';
        if(hour>=24&&mode<4)return false;
        size_t stop=at+8;u64 tail=0;unsigned w=0;
        if(stop+1<v.size()&&(v[stop]=='.'||v[stop]==',')&&digit(v[stop+1])){
            auto k=stop+1;
            while(k<v.size()&&digit(v[k])&&w<10){tail=10*tail+v[k++]-'0';w++;}
            if(w>9)return false;
            if(join!=':'&&w<3&&mode<4)return false;
        }else if(join!=':'&&mode<3)return false;
        count=3+(w>0);end=stop+(w?w+1:0);
        widths[0]=widths[1]=widths[2]=2;widths[3]=u8(w);
        item[0]=hour;item[1]=10*(v[at+3]-'0')+v[at+4]-'0';
        item[2]=10*(v[at+6]-'0')+v[at+7]-'0';item[3]=tail;
        seps[0]=seps[1]=join;if(w)seps[2]=v[stop];convention=1;return true;
    }
    bool identify(View raw,size_t first,unsigned style,bool protect){
        size_t p=first;
        unsigned digits=0;
        while(count<8){
            size_t q=p;u64 x=0;
            while(q<raw.size()&&digit(raw[q])){
                if(q-p+digits>=18)return false;
                x=10*x+(raw[q++]-'0');
            }
            widths[count]=u8(q-p);digits+=widths[count];item[count]=x;count++;
            end=q;
            if(q+1>=raw.size()||!separator(raw[q])||!digit(raw[q+1]))break;
            seps[count-1]=raw[q];p=q+1;
        }
        if(count<2||(protect&&((first&&alpha(raw[first-1]))||(end<raw.size()&&alpha(raw[end])))))return false;
        bool triplet=(count==3||count==4)&&seps[0]==':'&&seps[1]==':'&&item[1]<60&&item[2]<60&&widths[1]==2&&widths[2]==2;
        bool quad=count==4&&seps[0]=='.'&&seps[1]=='.'&&seps[2]=='.';
        if(quad)for(unsigned k=0;k<4;k++)quad&=item[k]<256&&widths[k]<=3;
        if(quad)convention=2;
        if(triplet)convention=1;
        if(style==1&&!convention)return false;
        if(style==2&&!convention&&count<3)return false;
        if(style==4&&!triplet)return false;
        if(style==5&&!quad)return false;
        if(style==6){
            if(!convention&&count<3)return false;
            for(unsigned k=1;k<count;k++)if(seps[k-1]!=seps[0]&&!convention)return false;
        }
        return true;
    }
    u64 emit(std::string& key)const{
        key.push_back(char(count));key.push_back(char(convention));
        u64 v=item[0];
        for(unsigned i=0;i<count;i++){
            if(i){v=v*radix(i,convention,widths[i])+item[i];key.push_back(seps[i-1]);}
            unsigned digits=widths[i];
            if(convention==2&&(digits==1||item[i]>=base(digits-1)))digits=0;
            key.push_back(char(digits));
        }
        return v;
    }
    static size_t spec(std::string_view key,size_t at){
        require(at<key.size(),"missing descriptor");
        unsigned n=u8(key[at]);
        require(n<=8,"descriptor size");
        size_t stop=at+1+2*n;
        require(stop<=key.size(),"short descriptor");
        return stop;
    }
    static size_t arity(std::string_view key,u8 mark){
        size_t j=0,start=0;
        while(j<maximum){
            auto p=key.find(char(mark),start);
            if(p==std::string::npos)break;
            start=spec(key,p+1);j++;
        }
        return j;
    }
    static void print(Buffer& b,size_t& pos,std::string_view key,size_t at,u64 x){
        unsigned n=u8(key[at]),scheme=u8(key[at+1]);
        if(n==1){
            u8 width=u8(key[at+2]);require(width&&width<=14&&scheme<=1&&pos+width<=b.size(),"hex shape");
            auto letters=scheme?"0123456789ABCDEF":"0123456789abcdef";
            pos+=width;
            for(unsigned q=0;q<width;q++){b[pos-q-1]=u8(letters[x&15]);x>>=4;}
            require(!x,"hex residual");return;
        }
        require(scheme<=2&&n>=2,"unrecognized convention");
        u64 temp[8];u8 widths[8];
        for(unsigned k=n;k-->0;){
            u8 w=u8(key[at+2+2*k]);widths[k]=w;
            require((w&&w<=18)||(w==0&&scheme==2),"field width");
            if(k){u64 r=radix(k,scheme,w);temp[k]=x%r;x/=r;}
            else temp[0]=x;
        }
        for(unsigned k=0;k<n;k++){
            if(k){require(pos<b.size(),"separator space");b[pos++]=key[at+1+2*k];}
            char digits[24];size_t len=std::to_chars(digits,digits+24,temp[k]).ptr-digits;
            size_t width=widths[k]?widths[k]:len;
            require(width>=len&&pos+width<=b.size(),"component expansion");
            if(width>len)memset(b.data()+pos,'0',width-len);
            memcpy(b.data()+pos+width-len,digits,len);pos+=width;
        }
    }
};
// Optional generic backend for byte slices, shared across all grammar controls.
// Adaptive 16-symbol order 0/1/2 counts. Table collisions pool observations.
struct Nibble{
    struct Row{
        u16 hist[16]{},mass=0;
        void push(unsigned z){
            if(mass>=4096){mass=0;for(auto& a:hist){a>>=1;mass+=a;}}
            ++hist[z];++mass;
        }
    };
    struct Prob{u32 freq[16],n=0;};
    std::array<Row,2> root{};
    std::vector<Row> shortterm,longterm;
    Nibble():shortterm(512),longterm(8192){}
    unsigned prev=0;
    template<class C>unsigned digit(C& code,unsigned flag,u8 z,unsigned head=0){
        auto& a=root[flag];
        auto& b=shortterm[flag*256+((head^prev)&255)];
        auto key=flag?(head&15)|(prev<<4):prev;
        auto& c=longterm[flag*4096+((key*2654435761u)>>20)];
        u32 wc=(16384u<<8)/(c.mass+6);
        u32 wb=6u*wc/(b.mass+8);
        u32 wa=8u*wb/(a.mass+2);
        Prob model;
        for(unsigned i=0;i<16;i++){
            auto v=(c.hist[i]*wc+b.hist[i]*wb+a.hist[i]*wa)>>8;
            model.freq[i]=1+v;model.n+=1+v;
        }
        auto sym=code.step(model,z);
        a.push(sym);b.push(sym);c.push(sym);return sym;
    }
    template<class C>u8 eat(C& code,u8 value){
        auto high=digit(code,0,value>>4);
        auto low=digit(code,1,value&15,high);
        auto result=u8((high<<4)|low);prev=((prev<<8)|result)&65535;
        return result;
    }
    struct Encoder{
        u64 pos=0;u32 extent=~u32(0),held=1;u8 lead=0;Buffer out;
        void move(){
            if(u32(pos)<0xff000000u||(pos>>32)){
                do{out.push_back(u8(lead+(pos>>32)));lead=255;}while(--held);
                lead=u8(u32(pos)>>24);
            }
            ++held;pos=u32(pos)<<8;
        }
        unsigned step(const Prob& model,u8 desired){
            unsigned lo=0;for(unsigned j=0;j<desired;j++)lo+=model.freq[j];
            auto step=extent/model.n;
            pos+=step*lo;extent=step*model.freq[desired];
            while(extent<(1u<<24)){extent<<=8;move();}
            return desired;
        }
    };
    struct Decoder{
        u32 pos=0,extent=~u32(0);Reader src;
        explicit Decoder(View s):src{s}{
            require(src.get()==0,"byte model prefix");
            for(int j=0;j<4;j++)pos=pos*256+src.get();
        }
        unsigned step(const Prob& model,u8){
            u32 step=extent/model.n;
            unsigned j=0;
            while(j<16&&pos>=step*model.freq[j]){pos-=step*model.freq[j];++j;}
            require(j<16,"byte model symbol");extent=step*model.freq[j];
            while(extent<(1u<<24)){extent<<=8;pos=pos*256+src.get();}
            return j;
        }
    };
    static Buffer compress(View v){
        Encoder e;Nibble state;
        for(auto x:v)state.eat(e,x);
        for(unsigned i=0;i<5;i++)e.move();
        return std::move(e.out);
    }
    static Buffer decode(Reader& in){
        auto n=in.count(limit);
        Decoder d(in.take(in.count(in.left())));Nibble state;Buffer out;out.reserve(n);
        while(out.size()<n)out.push_back(state.eat(d,0));
        d.src.end();require(!d.pos,"byte model final");return out;
    }
    static Buffer compete(View v,unsigned margin=30){
        if(v.size()<1000||v.size()>1400000)return {};
        auto prefix=v.first(std::min<size_t>(4096,v.size()));
        auto z=zpack(prefix,1).size();
        if(z*64<prefix.size())return {};
        auto b=compress(v);
        if(b.size()+margin>=v.size()||b.size()+margin>=xpack(v,1).size())return {};
        Buffer result;putnum(result,v.size());putnum(result,b.size());append(result,b);
        return result;
    }
};

struct Ledger {
    u8 mark=0;bool terminated=false;
    std::vector<u32> labels,context;
    std::vector<std::string> dictionary;
    std::array<Column,space> col;
    unsigned num=0;
    u32 rows()const{return u32(labels.size());}
    // Reuse one-cell descriptors for homogeneous-case hexadecimal words.
    // The first decimal in a word triggers the look-ahead. A leading run of
    // letters is rolled back only when still present literally at this point.
    bool word(View raw,size_t& start,unsigned& j,std::string& key,unsigned mode){
        if(!mode||mark=='0'||!digit(raw[start]))return false;
        size_t b=start;while(b&&alpha(raw[b-1]))--b;
        if(b&&digit(raw[b-1]))return false;
        size_t e=start+1;
        while(e<raw.size()&&(digit(raw[e])||alpha(raw[e])))++e;
        size_t n=e-b;
        unsigned threshold=mode==1?8:mode==2?4:mode==3?12:mode==4?16:mode==5?6:8;
        if(n<threshold||n>128)return false;
        bool lo=false,cap=false;
        for(size_t q=b;q<e;q++)if(!digit(raw[q])){
            auto x=raw[q]|32;if(x<'a'||x>'f')return false;
            if(raw[q]&32)lo=true;else cap=true;
        }
        if(lo==cap)return false;
        unsigned parts=unsigned((n+(mode==6?13:11))/(mode==6?14:12));
        if(mode==7)parts=(n+7)/8;
        if(j+parts>maximum||start-b>key.size())return false;
        if(start>b&&memcmp(raw.data()+b,key.data()+key.size()-(start-b),start-b))return false;
        key.resize(key.size()-(start-b));
        size_t pos=b;
        for(unsigned p=0;p<parts;p++){
            unsigned w=unsigned((e-pos+parts-p-1)/(parts-p));
            require(w>0&&w<=14,"hex span");
            u64 x=0;
            for(unsigned z=0;z<w;z++){
                unsigned ch=raw[pos++];x=16*x+(digit(ch)?ch-'0':(ch|32)-'a'+10);
            }
            key.push_back(char(mark));key.push_back(1);key.push_back(char(cap));key.push_back(char(w));
            col[j++].add(rows(),x,1);
        }
        start=e;return true;
    }
    void take(View raw,bool allow,unsigned bundle,unsigned mode,unsigned hex=1,unsigned time=2){
        bool protect=allow&&mode!=1;
        if(protect){
            while(mark<5&&!raw.empty()&&memchr(raw.data(),mark,raw.size()))mark++;
            if(mark==5){protect=false;mark='0';}
        }else mark='0';
        terminated=!raw.empty()&&raw.back()=='\n';
        std::unordered_map<std::string,u32> code;
        code.reserve(4096);labels.reserve(std::min<size_t>(100000,raw.size()/64+16));
        std::string key;
        for(size_t i=0;i<raw.size();){
            unsigned j=0;key.clear();
            do{
                size_t a=i;
                while(i<raw.size()&&raw[i]!='\n'&&(!digit(raw[i])||j==maximum))i++;
                if(i>a)key.append(reinterpret_cast<const char*>(raw.data()+a),i-a);
                if(i==raw.size()||raw[i]=='\n')break;
                if(time){
                    Bundle b;
                    if(b.clock_at(raw,i,time)){
                        key.push_back(char(mark));auto x=b.emit(key);
                        require(x<maxval,"clock span");
                        col[j++].add(rows(),x,1);i=b.end;continue;
                    }
                }
                if(hex&&word(raw,i,j,key,hex))continue;
                if(bundle){
                    Bundle b;
                    if(b.identify(raw,i,bundle,protect)){
                        key.push_back(char(mark));u64 value=b.emit(key);
                        require(value<maxval,"compound bound");
                        col[j++].add(rows(),value,1);i=b.end;continue;
                    }
                }
                size_t q=i+1;
                while(q<raw.size()&&digit(raw[q]))q++;
                bool before=i&&alpha(raw[i-1]),after=q<raw.size()&&alpha(raw[q]);
                bool keep=before||after;
                if(keep&&mode>=2){
                    switch(mode){
                        case 2:keep=before&&after;break;
                        case 3:keep=(before&&after)||q-i<3;break;
                        case 4:keep=after;break;
                        case 5:keep=before;break;
                        case 6:keep=q-i>3;break;
                        case 7:{
                            size_t left=i,right=q;
                            while(left&&alpha(raw[left-1]))--left;
                            while(right<raw.size()&&alpha(raw[right]))++right;
                            bool multiple=(left&&digit(raw[left-1]))||(right<raw.size()&&digit(raw[right]));
                            keep=multiple||(before&&after);break;
                        }
                        case 8:{
                            size_t left=i,right=q;
                            while(left&&alpha(raw[left-1]))--left;
                            while(right<raw.size()&&alpha(raw[right]))++right;
                            bool multiple=(left&&digit(raw[left-1]))||(right<raw.size()&&digit(raw[right]));
                            keep=multiple&&(q-i<6);break;
                        }
                        default:break;
                    }
                }
                if(protect&&keep){
                    key.append(reinterpret_cast<const char*>(raw.data()+i),q-i);i=q;continue;
                }
                while(i<q&&j<maximum){
                    size_t start=i,b=std::min(q,start+18);u64 x=0;
                    while(i<b)x=10*x+raw[i++]-'0';
                    col[j++].add(rows(),x,u8(b-start));key.push_back(char(mark));key.push_back(0);
                }
            }while(i<raw.size());
            if(i<raw.size())++i;
            auto [idx,fresh]=code.try_emplace(key,u32(code.size()));
            if(fresh)dictionary.push_back(key);
            labels.push_back(idx->second);context.push_back((idx->second<<6)|j);num=std::max(num,j);
        }
    }
    // A dormant field whose entire conditional stream equals its first value can
    // be represented once inside the literal. No dynamic state is spent on it.
    void fold_stable(unsigned rule){
        if(!rule||mark=='0'||!num)return;
        std::vector<unsigned> freq(dictionary.size());
        for(u32 id:labels)++freq[id];
        std::vector<std::array<u32,maximum>> first(dictionary.size());
        std::vector<std::array<u8,maximum>> stable(dictionary.size());
        unsigned threshold=rule==1?2:rule==2?8:rule==3?32:rule==4?1:2;
        size_t folded=0;
        for(unsigned j=0;j<num;++j){
            const auto& src=col[j];
            for(unsigned i=0;i<src.size();i++){
                auto k=labels[src.row[i]];
                if(freq[k]<threshold||(rule==5&&j<4))continue;
                auto& r=first[k][j];
                if(!r){r=i+1;stable[k][j]=1;folded+=freq[k];}
                else if(stable[k][j]&&(src.values[r-1]!=src.values[i]||src.widths[r-1]!=src.widths[i])){
                    stable[k][j]=0;folded-=freq[k];
                }
            }
        }
        if(!folded)return;
        for(size_t id=0;id<dictionary.size();id++){
            if(freq[id]<threshold)continue;
            std::string next;auto& word=dictionary[id];
            unsigned j=0;size_t begin=0;
            while(j<maximum){
                size_t pos=word.find(char(mark),begin);
                if(pos==std::string::npos)break;
                auto end=Bundle::spec(word,pos+1);
                if(stable[id][j]){
                    next.append(word,begin,pos-begin);
                    auto ix=first[id][j]-1;
                    u64 x=col[j].values[ix];u8 w=col[j].widths[ix];
                    if(!word[pos+1]){
                        char z[24];size_t len=std::to_chars(z,z+24,x).ptr-z;
                        require(len<=w,"fixed value");next.append(w-len,'0');next.append(z,len);
                    }else{
                        Buffer b(128);size_t written=0;Bundle::print(b,written,word,pos+1,x);
                        next.append(reinterpret_cast<const char*>(b.data()),written);
                    }
                }else next.append(word,begin,end-begin);
                begin=end;++j;
            }
            next.append(word,begin,std::string::npos);word.swap(next);
        }
        std::array<Column,space> next;
        std::array<u32,maximum> idx{};
        unsigned used=0;
        for(unsigned t=0;t<rows();t++){
            auto id=labels[t];unsigned n=context[t]&63,y=0;
            for(unsigned j=0;j<n;j++){
                auto& src=col[j];auto i=idx[j]++;
                if(!stable[id][j])next[y++].add(t,src.values[i],src.widths[i]);
            }
            context[t]=(id<<6)|y;used=std::max(used,y);
        }
        num=used;col.swap(next);
    }
    // Cache-free bisection of the label dictionary. A new entry in either
    // class still gets the next physical label number, so the literal
    // program and all temporal coordinates remain invariant.
    Buffer events(unsigned plan,unsigned limit)const{
        u32 next=0,n=std::min<size_t>(limit,labels.size());
        Buffer data;data.reserve(n);
        if(!plan){
            for(unsigned t=0;t<n;t++){
                u32 a=labels[t];
                if(a==next){data.push_back(0);next++;}else putnum(data,a+1);
            }
            return data;
        }
        std::vector<u32> count(dictionary.size()),id(dictionary.size());
        for(unsigned t=0;t<n;t++)count[labels[t]]++;
        unsigned low=0,high=0;Buffer tail;
        for(unsigned t=0;t<n;t++){
            auto k=labels[t];
            if(count[k]>=plan){
                if(!id[k])id[k]=++high;
                putnum(data,id[k]);
            }else{
                data.push_back(0);
                if(plan>2){
                    putnum(tail,id[k]);
                    if(!id[k])id[k]=++low;
                }
            }
        }
        append(data,tail);return data;
    }
    u32 event_labels(Reader& rd,size_t n,unsigned plan){
        u32 used=0;
        if(!plan){
            for(u32 t=0;t<n;t++){
                u32 k=rd.count(used);
                labels.push_back(k?k-1:used++);
            }
            return used;
        }
        std::vector<u32> head(n),first,second;
        u32 known=0;
        for(u32 i=0;i<n;i++){
            head[i]=rd.count(known+1);
            if(head[i]>known)++known;
        }
        for(auto code:head){
            if(code){
                if(code>first.size())first.push_back(used++);
                labels.push_back(first[code-1]);
            }else{
                auto q=plan>2?rd.count(second.size()):0;
                if(q)labels.push_back(second[q-1]);
                else{labels.push_back(used++);if(plan>2)second.push_back(used-1);}
            }
        }
        return used;
    }
    void write(Buffer& out,unsigned header=0,unsigned choice=0,bool extra=false) const {
        out.push_back(mark);out.push_back(terminated);putnum(out,labels.size());
        unsigned pick=choice;
        if(choice==1){
            pick=0;
            if(dictionary.size()>64&&labels.size()>=1024){
                size_t shortest=~size_t(0);
                for(unsigned k:{0u,2u,8u,64u,512u}){
                    auto raw=events(k,16384);
                    size_t price=zpack(raw,1).size();
                    if(price+(k?8:0)<shortest){pick=k;shortest=price;}
                }
            }
        }
        u8 split=header&2;
        auto sequence=events(pick,~u32(0));
        auto alt=extra?Nibble::compete(sequence,60):Buffer{};
        out.push_back(u8(split+!alt.empty()));putnum(out,pick);
        append(out,alt.empty()?sequence:alt);
        if(!split)for(auto& text:dictionary){
            putnum(out,text.size());
            append(out,View(reinterpret_cast<const u8*>(text.data()),text.size()));
        }
        else{
            Buffer descriptors;
            for(auto& text:dictionary){
                size_t start=0;
                for(unsigned j=0;j<maximum;j++){
                    auto pos=text.find(char(mark),start);if(pos==std::string::npos)break;
                    auto stop=Bundle::spec(text,pos+1);
                    append(out,View(reinterpret_cast<const u8*>(text.data()+start),pos+1-start));
                    append(descriptors,View(reinterpret_cast<const u8*>(text.data()+pos+1),stop-pos-1));
                    start=stop;
                }
                append(out,View(reinterpret_cast<const u8*>(text.data()+start),text.size()-start));
                out.push_back('\n');
            }
            append(out,descriptors);
        }
    }
    void read(Reader& rd,size_t n){
        mark=rd.get();u8 end=rd.get();require(end<2,"newline");terminated=end;
        size_t count=rd.count(n);labels.reserve(count);
        auto protocol=rd.get();require(protocol<=3,"scaffold layout");
        auto plan=rd.count(10000000);require(plan!=1,"rare code");
        u32 next=0;
        if(protocol&1){
            auto x=Nibble::decode(rd);Reader r{x};next=event_labels(r,count,plan);r.end();
        }else next=event_labels(rd,count,plan);
        std::vector<unsigned> widths(next);dictionary.reserve(next);
        if(!(protocol&2))for(u32 i=0;i<next;i++){
            auto text=rd.take(rd.count(std::min(2*n,rd.left())));
            dictionary.emplace_back(reinterpret_cast<const char*>(text.data()),text.size());
            unsigned j=unsigned(Bundle::arity(dictionary.back(),mark));
            widths[i]=j;num=std::max(num,j);
        }else{
            std::vector<View> pieces;pieces.reserve(next);
            for(u32 i=0;i<next;i++){
                require(rd.left(),"short literal pool");
                auto p=rd.b.data()+rd.pos;
                auto q=static_cast<const u8*>(memchr(p,'\n',rd.left()));
                require(q&&size_t(q-p)<=n,"literal length");
                pieces.push_back(rd.take(q-p));rd.get();
            }
            for(u32 i=0;i<next;i++){
                auto v=pieces[i];std::string text;unsigned j=0;size_t pos=0;
                while(pos<v.size()&&j<maximum){
                    auto start=v.data()+pos;
                    auto stop=static_cast<const u8*>(memchr(start,mark,v.size()-pos));
                    if(!stop)break;
                    text.append(reinterpret_cast<const char*>(start),stop-start+1);
                    auto ar=rd.get();require(ar<=8,"descriptor arity");
                    text.push_back(char(ar));auto z=rd.take(2*ar);
                    if(ar)text.append(reinterpret_cast<const char*>(z.data()),z.size());
                    pos=size_t(stop+1-v.data());j++;
                }
                if(pos<v.size())text.append(reinterpret_cast<const char*>(v.data()+pos),v.size()-pos);
                dictionary.push_back(std::move(text));widths[i]=j;num=std::max(num,j);
            }
        }
        size_t seen=0;
        for(u32 t=0;t<count;t++){
            auto length=widths[labels[t]];context.push_back((labels[t]<<6)|length);seen+=length;require(seen<=n,"too many values");
            for(unsigned j=0;j<length;j++)col[j].row.push_back(t);
        }
    }
    // Resolve event channels using only the literal dictionary and its use
    // counts. Repeated roles within a record receive distinct indices.
    std::vector<std::vector<u8>> route;
    void allocate(unsigned rule,bool reading){
        if(rule==0||!num)return;
        require(rule<=8,"unknown channel rule");
        std::vector<u32> weight(dictionary.size());
        for(auto v:labels)weight[v]++;
        std::vector<std::vector<u64>> signatures(dictionary.size());
        std::unordered_map<u64,u32> freq;
        for(size_t id=0;id<dictionary.size();++id){
            const std::string& word=dictionary[id];
            size_t begin=0;
            auto& row=signatures[id];
            std::array<u32,maximum> seen{};
            while(row.size()<maximum){
                auto q=word.find(char(mark),begin);
                if(q==std::string::npos)break;
                size_t after=Bundle::spec(word,q+1);
                u32 h=1;
                auto mix=[&](u32 c){h=h*16777619u+c;};
                auto cls=[](u8 x){return alpha(x)?257u:x<=32?258u:u32(x);};
                if(rule==1||rule==2||rule==6){
                    mix(q==begin?259u:cls(word[q-1]));
                    if(rule!=1)mix(after==word.size()?260u:cls(word[after]));
                }
                if(rule==3||rule==4){
                    size_t len=std::min<size_t>(q-begin,rule==3?5:12);
                    for(size_t u=q-len;u<q;u++)mix(u8(word[u]));
                }
                if(rule==5)mix(Bundle::arity(word,mark));
                if(rule==7)mix(unsigned(row.size()));
                if(rule==8&&q!=begin&&word[q-1]!=' ')mix(cls(word[q-1]));
                u8 m=word[q+1];
                if(rule!=5&&m){
                    mix(270+m);mix(word[q+2]);
                    for(unsigned u=1;u<m;u++)mix(u8(word[q+2+2*u]));
                }
                if(rule==6)mix(unsigned(row.size()));
                u64 index=0;
                for(size_t t=0;t<row.size();t++)index+=(seen[t]==h);
                seen[row.size()]=h;
                u64 role=(u64(h)<<6)|index;
                row.push_back(role);freq[role]+=weight[id];begin=after;
            }
        }
        constexpr unsigned extra=space-maximum;
        std::vector<std::pair<u32,u64>> popular;
        for(auto [k,n]:freq)if(n>=std::max<u32>(32,rows()/150))popular.emplace_back(n,k);
        std::sort(popular.begin(),popular.end(),[](auto a,auto b){
            return a.first==b.first?a.second<b.second:a.first>b.first;
        });
        std::unordered_map<u64,u8> compact;
        for(unsigned i=0;i<std::min<size_t>(extra,popular.size());i++)compact[popular[i].second]=u8(i+maximum);
        std::array<u8,space> rank{};rank.fill(255);
        unsigned allocated=0;route.resize(dictionary.size());
        for(size_t id=0;id<dictionary.size();++id){
            auto& code=route[id];unsigned j=0;
            for(auto signature:signatures[id]){
                auto it=compact.find(signature);
                unsigned index=it==compact.end()?j:it->second;
                if(rank[index]==255)rank[index]=u8(allocated++);
                code.push_back(rank[index]);j++;
            }
        }
        std::array<Column,space> result;
        std::array<u32,maximum> index{};
        for(unsigned t=0;t<rows();t++){
            auto& path=route[labels[t]];
            for(unsigned j=0;j<path.size();j++){
                auto& src=col[j];u32 i=index[j]++;
                require(i<src.row.size()&&src.row[i]==t,"ordinal index");
                auto& dst=result[path[j]];
                require(dst.row.empty()||dst.row.back()<t,"channel collision");
                if(reading)dst.row.push_back(t);
                else dst.add(t,src.values[i],src.widths[i]);
            }
        }
        for(unsigned j=0;j<num;j++)require(index[j]==col[j].size(),"channel total");
        col.swap(result);num=allocated;
    }
    Buffer bytes(size_t n)const{
        Buffer out(n);size_t pos=0;
        std::array<u32,space> idx{};
        for(u32 t=0;t<rows();++t){
            auto& key=dictionary[labels[t]];size_t k=0;unsigned j=0;
            while(k<key.size()&&j<maximum){
                auto stop=key.find(char(mark),k);
                if(stop==std::string::npos)break;
                require(pos+stop-k<=n,"literal extent");
                if(stop>k){memcpy(out.data()+pos,key.data()+k,stop-k);pos+=stop-k;}
                u32 slot=route.empty()?j:route[labels[t]][j];
                const auto& c=col[slot];auto q=idx[slot]++;
                require(q<c.size()&&c.row[q]==t,"wrong event");
                auto v=c.values[q];u8 digits=c.widths[q];
                size_t advance=Bundle::spec(key,stop+1);
                if(key[stop+1]!=0){
                    Bundle::print(out,pos,key,stop+1,v);k=advance;++j;continue;
                }
                char buf[24];size_t written=std::to_chars(buf,buf+24,v).ptr-buf;
                size_t size=digits?digits:written;
                require(v<maxval&&written<=size&&size<=18&&pos+size<=n,"decimal extent");
                if(size>written)memset(out.data()+pos,'0',size-written);
                memcpy(out.data()+pos+size-written,buf,written);pos+=size;
                ++j;k=advance;
            }
            if(k<key.size()){
                require(pos+key.size()-k<=n,"final text extent");
                memcpy(out.data()+pos,key.data()+k,key.size()-k);pos+=key.size()-k;
            }
            if(t+1<rows()||terminated){require(pos<n,"row terminator");out[pos++]='\n';}
        }
        require(pos==n,"output size");return out;
    }
};
inline void put_width(Buffer& out,const Column& c){
    static constexpr auto p=[](){std::array<u64,19> v{1};for(unsigned k=1;k<19;k++)v[k]=10*v[k-1];return v;}();
    bool fixed=true,natural=true;
    for(unsigned i=0;i<c.size();i++){
        auto s=c.widths[i];fixed&=s==c.widths[0];natural&=s==1||c.values[i]>=p[s-1];
    }
    u8 tag=fixed?c.widths[0]:natural?0:19;
    out.push_back(tag);
    if(tag==19)for(unsigned i=0;i<c.size();i++){
        u8 t=c.widths[i];out.push_back((t>1&&c.values[i]<p[t-1])?t:0);
    }
}
inline void take_width(Reader& r,Column& c){
    auto mode=r.get();require(mode<=19,"width");
    if(mode==19){
        auto v=r.take(c.size());c.widths.assign(v.begin(),v.end());
    }else c.widths.assign(c.size(),mode);
}
// A zero-order event clock. Only entire byte-identical records repeat,
// including their newline state. Its payload is paid in the containing frame.
inline Buffer pack_intervals(View raw,Buffer& out,bool permit){
    if(!permit||raw.size()<1024){out.push_back(0);return {};}
    auto end_of=[&](size_t k){
        auto next=static_cast<const u8*>(memchr(raw.data()+k,'\n',raw.size()-k));
        return next?size_t(next-raw.data())+1:raw.size();
    };
    size_t start=0,previous=0,duplicates=0,seen=0;
    while(start<raw.size()&&seen<2048){
        size_t end=end_of(start);
        if(seen&&start-previous==end-start&&!memcmp(raw.data()+previous,raw.data()+start,end-start))++duplicates;
        previous=start;start=end;++seen;
    }
    if(duplicates*16<seen){out.push_back(0);return {};}
    Buffer distinct,lengths;
    for(size_t i=0;i<raw.size();){
        auto j=end_of(i);size_t length=j-i;u32 repeat=0;
        append(distinct,raw.subspan(i,length));
        while(j+length<=raw.size()&&raw[i+length-1]=='\n'&&!memcmp(raw.data()+i,raw.data()+j,length)){
            ++repeat;j+=length;
        }
        putnum(lengths,repeat);i=j;
    }
    if(distinct.size()+lengths.size()+16>=raw.size()){out.push_back(0);return {};}
    out.push_back(1);putnum(out,distinct.size());putnum(out,lengths.size());append(out,lengths);return distinct;
}
inline Buffer duplicate(View sparse,View intervals,size_t n){
    Reader r{intervals};Buffer b;b.reserve(n);
    for(size_t k=0;k<sparse.size();){
        auto stop=static_cast<const u8*>(memchr(sparse.data()+k,'\n',sparse.size()-k));
        auto end=stop?size_t(stop-sparse.data())+1:sparse.size();
        size_t times=1+r.count(n);
        require((end-k)*times<=n-b.size(),"expanded length");
        require(times==1||stop,"invalid terminal repetition");
        for(size_t q=0;q<times;q++)append(b,sparse.subspan(k,end-k));
        k=end;
    }
    r.end();require(b.size()==n,"byte count");return b;
}


inline void write_residuals(Buffer& out,const std::vector<u64>& v,bool sparse){
    if(!sparse){for(auto x:v)putnum(out,x);return;}
    for(size_t i=0;i<v.size();){
        auto b=i;while(i<v.size()&&!v[i])i++;
        putnum(out,i-b);
        if(i<v.size())putnum(out,v[i++]-1);
    }
}
inline std::vector<u64> get_residuals(Reader& r,size_t n,bool sparse){
    std::vector<u64> out(n);
    if(!sparse){for(auto& x:out)x=r.count(8000000000000000000ull);return out;}
    for(size_t i=0;i<n;){
        i+=r.count(n-i);
        if(i<n)out[i++]=1+r.count(8000000000000000000ull);
    }
    return out;
}
inline Buffer dictionary(const Column& c,unsigned n){
    Buffer b;std::unordered_map<u64,u32> seen;
    std::vector<u64> v;
    for(unsigned t=0;t<n;t++){
        auto x=c.values[t];auto [it,newval]=seen.try_emplace(x,u32(v.size()));
        if(newval){v.push_back(x);b.push_back(0);}
        else putnum(b,1+it->second);
    }
    Int prev=0;
    for(u64 x:v){putnum(b,fold(Int(x)-prev));prev=Int(x);}
    return b;
}
inline void unbook(Reader& r,Column& c){
    auto n=c.size();c.values.resize(n);
    u32 count=0;
    for(auto& x:c.values){
        auto k=r.count(count);
        x=k?k-1:count++;
    }
    std::vector<u64> dict(count);Int p=0;
    for(auto& z:dict){
        p+=unfold(r.count(2*maxval));
        require(p>=0&&u64(p)<maxval,"book range");z=u64(p);
    }
    for(auto& x:c.values)x=dict[x];
}
inline void planes(Buffer& out,const std::vector<u64>& v){
    u64 u=0;for(auto x:v)u|=x;
    u8 len=u8((std::bit_width(u)+7)/8);out.push_back(len);
    for(unsigned t=0;t<len;t++)for(auto x:v)out.push_back(u8(x>>(8*t)));
}
inline std::vector<u64> unplane(Reader& r,size_t n){
    u8 len=r.get();require(len<=8&&n*len<=r.left(),"byte planes");std::vector<u64> v(n);
    for(unsigned t=0;t<len;t++)for(auto& x:v)x|=u64(r.get())<<(8*t);
    for(auto x:v)require(x<=8000000000000000000ull,"magnitude bound");
    return v;
}
inline void runs(Buffer& out,const std::vector<u64>& v){
    // An innovation streak with constant residual may be a sustained
    // completion of a nonzero expert. Its extent is independent of value.
    for(size_t i=0;i<v.size();){
        auto b=i++;while(i<v.size()&&v[i]==v[b])++i;
        putnum(out,v[b]);putnum(out,i-b-1);
    }
}
inline std::vector<u64> unruns(Reader& r,size_t n){
    std::vector<u64> v;v.reserve(n);
    while(v.size()<n){
        auto x=r.count(8000000000000000000ull);
        auto m=r.count(n-v.size()-1)+1;v.insert(v.end(),m,x);
    }
    return v;
}



struct Civil {
    u8 marker=0;size_t rest=0;
    std::vector<std::string> shapes;
    std::vector<u32> labels;
    std::array<Column,10> channel;
    struct Stamp {size_t start=0,stop=0;u64 ticks=0;u8 resolution=0;std::string shape;};
    inline static bool two(View v,size_t i){return digit(v[i])&&digit(v[i+1]);}
    inline static unsigned pair(View v,size_t i){return 10*(v[i]-'0')+(v[i+1]-'0');}
    inline static bool date_join(u8 x){return x=='/'||x=='-'||x=='.';}
    static bool name(View v,size_t p,bool month){
        if(p+3>v.size())return false;
        auto k=std::string_view(reinterpret_cast<const char*>(v.data()+p),3);
        constexpr std::string_view months="JanFebMarAprMayJunJulAugSepOctNovDec";
        constexpr std::string_view days="MonTueWedThuFriSatSun";
        auto pos=(month?months:days).find(k);return pos!=std::string_view::npos&&pos%3==0;
    }
    static size_t anchor(View v,size_t p){
        if(p<5)return p;
        auto sep=v[p-1];
        if(sep!='T'&&sep!=' '&&sep!=':'&&sep!='-')return p;
        // Recognize the punctuation pattern of two/three numeric fields,
        // a day and abbreviated month, or an abbreviated month and day.
        size_t q=p-1;
        if(q>=10&&date_join(v[q-3])&&v[q-6]==v[q-3]&&two(v,q-2)&&two(v,q-5)&&two(v,q-8)&&two(v,q-10))
            return q-10;
        if(q>=11&&date_join(v[q-5])&&v[q-9]==v[q-5]&&two(v,q-2)&&two(v,q-4)&&two(v,q-11)&&name(v,q-8,true))
            return q-11;
        if(q>=8&&date_join(v[q-3])&&v[q-6]==v[q-3]&&two(v,q-2)&&two(v,q-5)&&two(v,q-8))
            return q-8;
        if(q>=5&&date_join(v[q-3])&&two(v,q-2)&&two(v,q-5))return q-5;
        if(q>=5&&digit(v[q-1])){
            size_t b=q-1;if(b&&digit(v[b-1]))--b;
            unsigned space=0;while(b&&v[b-1]==' '&&space<2){++space;--b;}
            if(space&&b>=3&&name(v,b-3,true)){
                b-=3;if(b>=4&&v[b-1]==' '&&name(v,b-4,false))b-=4;
                return b;
            }
        }
        return p;
    }
    static bool extract(View row,unsigned option,Stamp& s){
        if(row.size()<8)return false;
        size_t limit=std::min<size_t>(option>=4?512:96,row.size()-8);
        for(size_t i=0;i<=limit;i++){
            auto split=row[i+2];
            if(split!=':'&&!((option==3||option==4||option==6)&&split=='.'))continue;
            if(row[i+5]!=split||!two(row,i)||!two(row,i+3)||!two(row,i+6))continue;
            if((i&&digit(row[i-1]))||(i+8<row.size()&&digit(row[i+8])))continue;
            auto a=pair(row,i),b=pair(row,i+3),c=pair(row,i+6);
            if(a>=24||b>=60||c>=60)continue;
            size_t stop=i+8;u64 value=(a*60+b)*60+c;
            unsigned precision=0;u8 fraction=0;
            if(stop+1<row.size()&&(row[stop]=='.'||row[stop]==',')&&digit(row[stop+1])){
                fraction=row[stop++];
                while(stop<row.size()&&digit(row[stop])&&precision<10){value=10*value+row[stop++]-'0';precision++;}
                if(precision>9)continue;
            }
            if(split!=':'&&precision<3)continue;
            s.start=option>=2?anchor(row,i):i;
            if(option==5||option==6){
                bool contains_text=false;
                for(auto j=s.start;j<i;j++)if(alpha(row[j])&&row[j]!='T')contains_text=true;
                if(!contains_text)s.start=i;
            }
            s.stop=stop;s.ticks=value;s.resolution=u8(precision);
            s.shape.clear();s.shape.push_back(char(precision));s.shape.push_back(char(split));s.shape.push_back(char(fraction));
            s.shape.append(reinterpret_cast<const char*>(row.data()+s.start),i-s.start);
            return true;
        }
        return false;
    }
    static View line(View raw,size_t& pos){
        auto start=pos;auto q=static_cast<const u8*>(memchr(raw.data()+pos,'\n',raw.size()-pos));
        size_t stop=q?size_t(q-raw.data()):raw.size();pos=stop+bool(q);return raw.subspan(start,stop-start);
    }
    Buffer prepare(View raw,unsigned option){
        if(!option||raw.size()<16)return {};
        unsigned hits=0,probe=0;
        Stamp stamp;
        for(size_t start=0;start<raw.size()&&probe<768;probe++){
            auto row=line(raw,start);hits+=extract(row,option,stamp);
        }
        if(hits*6<probe)return {};
        for(u8 k:{6,7,8,11,12,14,15,16,17,18,19,20,21,22,23,24})
            if(!memchr(raw.data(),k,raw.size())){marker=k;break;}
        if(!marker)return {};
        Buffer tmp;tmp.reserve(raw.size());
        std::unordered_map<std::string,u32> keys;
        for(size_t pos=0;pos<raw.size();){
            size_t begin=pos;auto row=line(raw,pos);
            if(!extract(row,option,stamp)){labels.push_back(0);append(tmp,raw.subspan(begin,pos-begin));continue;}
            auto [it,fresh]=keys.try_emplace(stamp.shape,u32(keys.size()+1));
            if(fresh)shapes.push_back(stamp.shape);
            channel[stamp.resolution].add(u32(labels.size()),stamp.ticks,16);
            labels.push_back(it->second);
            append(tmp,row.first(stamp.start));tmp.push_back(marker);
            append(tmp,raw.subspan(begin+stamp.stop,pos-begin-stamp.stop));
        }
        rest=tmp.size();return tmp;
    }
    void write(Buffer& out)const{
        out.push_back(marker);if(!marker)return;
        putnum(out,rest);putnum(out,shapes.size());
        for(auto& s:shapes){
            putnum(out,s.size());append(out,View(reinterpret_cast<const u8*>(s.data()),s.size()));
        }
        for(auto z:labels)putnum(out,z);
    }
    void read(Reader& rd,size_t size,unsigned rows){
        marker=rd.get();if(!marker){rest=size;return;}
        rest=rd.count(size);
        auto n=rd.count(rows);
        for(u32 j=0;j<n;j++){
            auto v=rd.take(rd.count(40));
            require(v.size()>=3&&v[0]<=9,"clock program");
            shapes.emplace_back(reinterpret_cast<const char*>(v.data()),v.size());
        }
        for(u32 i=0;i<rows;i++){
            u32 z=rd.count(n);labels.push_back(z);
            if(z)channel[u8(shapes[z-1][0])].row.push_back(i);
        }
    }
    Buffer restore(View packed,size_t size)const{
        require(marker&&packed.size()==rest,"clock buffer");
        Buffer out;out.reserve(size);std::array<u32,10> rank{};size_t i=0;
        auto emit=[&](unsigned d){out.push_back(u8('0'+d/10));out.push_back(u8('0'+d%10));};
        for(auto z:labels){
            require(i<packed.size(),"clock row count");
            auto s=i;auto row=line(packed,i);
            if(!z){append(out,packed.subspan(s,i-s));continue;}
            auto loc=std::find(row.begin(),row.end(),marker);require(loc!=row.end(),"clock field absent");
            auto pos=size_t(loc-row.begin());
            append(out,row.first(pos));auto& shape=shapes[z-1];auto prec=u8(shape[0]);
            auto x=channel[prec].values[rank[prec]++];
            char digits[10];
            for(unsigned k=prec;k-->0;){digits[k]=char('0'+x%10);x/=10;}
            require(x<86400,"time of day");
            append(out,View(reinterpret_cast<const u8*>(shape.data()+3),shape.size()-3));
            emit(x/3600);out.push_back(shape[1]);emit((x/60)%60);out.push_back(shape[1]);emit(x%60);
            if(prec){out.push_back(shape[2]);out.insert(out.end(),digits,digits+prec);}
            append(out,packed.subspan(s+pos+1,i-s-pos-1));
        }
        require(i==packed.size()&&out.size()==size,"clock expansion");return out;
    }
};


struct Config {
    unsigned physics=3,primary=3,contract=2,flag=1,admission=8;
    unsigned roles=2,lex=7,hex=1,bundle=1,dormant=1,calendar=2,header=1,timeview=5;
    unsigned trial=2048,pairing=1,method=0,toll=6,fee=24,frequency=16,quota=192;
    unsigned emit=3,offset=2,compete=1,tariff=24;
    bool packed=true,streaks=true,intervals=true,filter=true;
};

enum Representation:u8{Raw,Step,Slope,Flip,Low,Wrap,Table,rep_count};
enum Kind:u8{Variable,Gap,Plane,Uniform,kind_count};
inline std::vector<u64> transform(const Column& c,unsigned n,Representation rep,Buffer& out){
    std::vector<u64> values;values.reserve(n);Int lo=0,span=0;
    if(rep==Low||rep==Wrap){
        auto range=std::minmax_element(c.values.begin(),c.values.begin()+n);
        lo=Int(*range.first);span=Int(*range.second)-lo+1;
        putnum(out,u64(lo));if(rep==Wrap)putnum(out,u64(span));
    }
    Int prev=lo,step=0;
    for(unsigned i=0;i<n;i++){
        auto x=Int(c.values[i]);Int diff=x-prev;
        u64 v;
        if(rep==Raw)v=u64(x);
        else if(rep==Step)v=fold(diff);
        else if(rep==Slope)v=fold(diff-step);
        else if(rep==Flip)v=u64(x)^u64(prev);
        else if(rep==Low)v=u64(x-lo);
        else{
            auto delta=diff;
            if(delta>span/2)delta-=span;else if(delta<-(span/2))delta+=span;
            v=fold(delta);
        }
        values.push_back(v);prev=x;step=diff;
    }
    return values;
}
inline void encode_values(Buffer& dest,const std::vector<u64>& v,Kind mode){
    if(mode==Plane)planes(dest,v);
    else if(mode==Uniform)runs(dest,v);
    else write_residuals(dest,v,mode==Gap);
}
inline size_t estimate(View v){
    if(v.size()<56)return v.size();
    return std::min(v.size(),zpack(v,1).size());
}
inline u8 choose(const Column& c,const Config& cfg,size_t* objective=nullptr){
    unsigned n=std::min<size_t>(cfg.trial,c.size());size_t best=~size_t(0);u8 chosen=Step;
    for(unsigned rep=0;rep<rep_count;rep++){
        if(!cfg.packed&&rep!=Step)continue;
        if(rep==Table){
            if(n<24)continue;
            auto u=estimate(dictionary(c,n));
            if(u<best){best=u;chosen=Table;}
            continue;
        }
        Buffer header;auto v=transform(c,n,Representation(rep),header);
        u32 exact=0,repeat=0;
        for(unsigned t=0;t<n;t++){exact+=v[t]==0;repeat+=t>0&&v[t]==v[t-1];}
        for(unsigned m=0;m<kind_count;m++){
            if(!cfg.packed&&m!=Variable)continue;
            if(m==Gap&&exact*4<n)continue;
            if(m==Uniform&&(repeat*3<n||!cfg.streaks))continue;
            if(m==Plane&&n<8)continue;
            Buffer bytes(header);encode_values(bytes,v,Kind(m));
            auto cost=estimate(bytes);
            if(cost<best){best=cost;chosen=u8(rep+8*m);}
        }
    }
    if(objective)*objective=best;
    return chosen;
}
inline void vector_wire(Buffer& out,const Column& c,u8 id){
    out.push_back(id);
    auto rep=Representation(id%8);
    if(rep==Table){append(out,dictionary(c,c.size()));return;}
    auto v=transform(c,c.size(),rep,out);
    encode_values(out,v,Kind(id/8));
}
inline void read_vector(Reader& r,Column& c){
    auto tag=r.get();require(tag/8<kind_count&&tag%8<rep_count,"representation");
    auto rep=Representation(tag%8);auto form=Kind(tag/8);
    if(rep==Table){unbook(r,c);return;}
    auto n=c.size();Int lo=0,span=0;
    if(rep==Low||rep==Wrap)lo=Int(r.count(maxval-1));
    if(rep==Wrap){span=Int(r.count(maxval-lo));require(span>0,"zero span");}
    auto v=form==Plane?unplane(r,n):form==Uniform?unruns(r,n):get_residuals(r,n,form==Gap);
    c.values.resize(n);
    Int prev=lo,step=0;
    for(unsigned i=0;i<n;i++){
        u64 y=v[i];require(y<=4*maxval,"innovation overflow");Int x=0;
        switch(rep){
            case Raw:x=Int(y);break;
            case Step:x=prev+unfold(y);break;
            case Slope:x=prev+step+unfold(y);break;
            case Flip:x=Int(y^u64(prev));break;
            case Low:x=lo+Int(y);break;
            case Wrap:
                x=prev+unfold(y);
                if(x>=lo+span)x-=span;else if(x<lo)x+=span;
                require(x>=lo&&x<lo+span,"wrap");break;
            default:require(false,"representation");
        }
        require(x>=0&&x<Int(maxval),"scalar bounds");step=x-prev;prev=x;
        c.values[i]=u64(x);
    }
}


inline void write_wire(Buffer& out,const Column& c,u8 id,const Config& cfg){
    auto at=out.size();vector_wire(out,c,id);
    if((cfg.compete&2)&&(out.size()-at)>=1000){
        auto alt=Nibble::compete(View(out).subspan(at),48);
        if(!alt.empty()){out.resize(at);out.push_back(128);append(out,alt);}
    }
}
inline void read_wire(Reader& r,Column& c){
    require(r.left(),"missing wire");
    if(r.b[r.pos]!=128){read_vector(r,c);return;}
    r.get();auto x=Nibble::decode(r);Reader sub{x};read_vector(sub,c);sub.end();
}
struct Flow {
    using Cap=Int;
    struct Edge{u32 v,dual;Cap left;};
    std::vector<std::vector<Edge>> adj;
    std::vector<u32> levels,cursor,q;
    explicit Flow(u32 n):adj(n),levels(n),cursor(n),q(n){}
    void arc(u32 a,u32 b,Cap c){
        require(a<adj.size()&&b<adj.size()&&c>=0,"flow indices");
        if(!c||a==b)return;
        auto u=u32(adj[a].size()),v=u32(adj[b].size());
        adj[a].push_back({b,v,c});adj[b].push_back({a,u,0});
    }
    bool breadth(u32 src,u32 sink){
        std::fill(levels.begin(),levels.end(),missing);
        q[0]=src;levels[src]=0;size_t end=1;
        for(size_t i=0;i<end;i++){
            auto u=q[i];auto k=levels[u]+1;
            for(auto& e:adj[u])if(e.left>0&&levels[e.v]==missing){
                levels[e.v]=k;q[end++]=e.v;
            }
        }
        return levels[sink]!=missing;
    }
    Cap push(u32 u,u32 sink,Cap amount){
        if(u==sink)return amount;
        auto& p=cursor[u];
        while(p<adj[u].size()){
            auto& edge=adj[u][p];
            if(edge.left>0&&levels[edge.v]==levels[u]+1){
                auto v=push(edge.v,sink,std::min(amount,edge.left));
                if(v){edge.left-=v;adj[edge.v][edge.dual].left+=v;return v;}
            }
            ++p;
        }
        return 0;
    }
    Cap solve(u32 s,u32 t){
        Cap sent=0;
        while(breadth(s,t)){
            std::fill(cursor.begin(),cursor.end(),0);
            while(auto x=push(s,t,1ll<<60))sent+=x;
        }
        return sent;
    }
};
constexpr unsigned groups=1024;
struct Site {u32 a,b;};
using Code=std::vector<u8>;
struct Weight {Int left=0,right=0;};
struct Program {
    std::vector<Site> site;
    std::vector<Weight> unary;
    std::unordered_map<u64,Weight> pairs;
    void resize(){
        unary.resize(site.size());
        pairs.reserve(std::min<size_t>(32768,site.size()*8));
    }
    void credit(u32 i,u32 j,unsigned side,Int gain){
        if(gain<=0)return;
        if(i>j)std::swap(i,j);
        auto& score=i==j?unary[i]:pairs[(u64(i)<<32)|j];
        if(side)score.right+=gain;else score.left+=gain;
    }
    Int utility(const Code& y,Int charge)const{
        require(y.size()==site.size(),"site count");
        std::array<bool,groups> left{},right{};Int gain=0;
        for(unsigned i=0;i<site.size();i++){
            auto& s=site[i];
            bool& present=y[i]?right[s.b]:left[s.a];
            if(!present)gain-=charge;
            present=true;gain+=y[i]?unary[i].right:unary[i].left;
        }
        for(auto [key,p]:pairs){
            auto i=u32(key>>32),j=u32(key);
            if(y[i]==y[j])gain+=y[i]?p.right:p.left;
        }
        return gain;
    }
    Code best(Int fee)const{
        u32 n=u32(site.size()),A=n,B=n+groups,s=n+2*groups,t=s+1;
        Flow net(t+1);
        Int total=0;
        for(u32 i=0;i<n;i++){
            const auto& a=unary[i];total+=a.left+a.right;
            net.arc(s,i,a.left);net.arc(i,t,a.right);
        }
        for(auto [id,p]:pairs){
            u32 x=u32(id>>32),y=u32(id);
            total+=p.left+p.right;
            // The forgone reward is paid once unless both sites use
            // the corresponding side. These arcs are never negative.
            net.arc(s,x,p.left);net.arc(x,y,p.left);
            net.arc(x,t,p.right);net.arc(y,x,p.right);
        }
        // A lexical handle costs once even if many sites select it.
        if(fee){
            auto inf=total+Int(2*groups)*fee+1;
            std::array<u8,groups> seenL{},seenR{};
            for(u32 i=0;i<n;i++){
                auto a=site[i].a,b=site[i].b;
                net.arc(i,A+a,inf);net.arc(B+b,i,inf);
                if(!seenL[a]){net.arc(A+a,t,fee);seenL[a]=1;}
                if(!seenR[b]){net.arc(s,B+b,fee);seenR[b]=1;}
            }
        }
        auto loss=net.solve(s,t);Code ans(n);
        for(u32 i=0;i<n;i++)ans[i]=u8(net.levels[i]==missing);
        require(utility(ans,fee)==total-loss,"binding objective");
        return ans;
    }
    Code choose(unsigned method,unsigned fee)const{
        if(method==0||method==7)return best(fee);
        auto n=site.size();Code y(n,u8(method==2));
        if(method==1||method==2||method==5||method==6)return y;
        std::vector<Weight> scores=unary;
        for(auto [id,p]:pairs){
            u32 i=u32(id>>32),j=u32(id);
            scores[i].left+=p.left;scores[i].right+=p.right;
            scores[j].left+=p.left;scores[j].right+=p.right;
        }
        for(unsigned i=0;i<n;i++)y[i]=u8(scores[i].right>scores[i].left);
        if(method==3)return y;
        struct Neighbor{u32 node;Weight weight;};
        std::vector<std::vector<Neighbor>> links(n);
        for(auto [id,p]:pairs){
            u32 i=u32(id>>32),j=u32(id);
            links[i].push_back({j,p});links[j].push_back({i,p});
        }
        std::array<unsigned,groups> usedL{},usedR{};
        for(unsigned i=0;i<n;i++)(y[i]?usedR[site[i].b]:usedL[site[i].a])++;
        for(unsigned turn=0;turn<8;turn++){
            unsigned change=0;
            for(unsigned i=0;i<n;i++){
                auto& l=usedL[site[i].a];auto& r=usedR[site[i].b];
                --(y[i]?r:l);
                Int delta=unary[i].left-unary[i].right;
                if(!l)delta-=fee;
                if(!r)delta+=fee;
                for(auto [j,v]:links[i])delta+=y[j]?-v.right:v.left;
                u8 before=y[i];if(delta)y[i]=u8(delta<0);
                change+=before!=y[i];++(y[i]?r:l);
            }
            if(!change)break;
        }
        return y;
    }
};


inline u64 displace(Int x,Int y){
    Int z=x-y;
    if(z>=Int(maxval/2))z-=Int(maxval);
    else if(z< -Int(maxval/2))z+=Int(maxval);
    return fold(z);
}
inline Int place(u64 v,Int y){
    Int x=y+unfold(v);
    if(x<0)x+=Int(maxval);else if(x>=Int(maxval))x-=Int(maxval);
    return x;
}
inline Int charge(u64 x){return 2*std::bit_width(x+1)-1;}
// An expression site is a consumer of one language. As a producer it
// exports its native language or pays once to export both. For fixed
// requests the optimal second port has a closed-form break-even test.
struct PortPlan {
    struct Link{u32 to,from;unsigned side;Int saving;};
    std::vector<Link> edges;
    struct Assignment{Code take,extra;};
    void grant(u32 to,u32 from,unsigned side,Int saving){
        if(saving>0)edges.push_back({to,from,side,saving});
    }
    Assignment expand(const Program& tree,Code take,Int tariff)const{
        std::vector<Int> requested(take.size());
        for(auto e:edges)if(take[e.to]==e.side&&take[e.from]!=e.side)requested[e.from]+=e.saving;
        Code extra(take.size());
        for(u32 k=0;k<take.size();k++)extra[k]=u8(requested[k]>tariff);
        require(tree.site.size()==take.size(),"port size");
        return {std::move(take),std::move(extra)};
    }
    Int value(const Program& tree,const Assignment& a,Int fee,Int tariff)const{
        Int gain=0;std::array<bool,groups> L{},R{};
        for(u32 i=0;i<a.take.size();i++){
            auto s=tree.site[i];auto& opened=a.take[i]?R[s.b]:L[s.a];
            if(!opened)gain-=fee;
            opened=true;
            if(a.extra[i])gain-=tariff;
        }
        for(auto e:edges)if(a.take[e.to]==e.side&&(a.extra[e.from]||a.take[e.from]==e.side))gain+=e.saving;
        return gain;
    }
    Assignment optimum(const Program& tree,Int fee,Int tariff)const{
        u32 n=tree.site.size(),A=3*n,B=A+groups,s=B+groups,t=s+1;
        Flow net(t+1);Int total=0;
        for(auto e:edges){
            auto src=e.from+(e.side?2*n:n);
            auto k=e.to;total+=e.saving;
            // A penalty of saving unless both participants are on the requested side.
            if(!e.side){net.arc(s,k,e.saving);net.arc(k,src,e.saving);}
            else{net.arc(k,t,e.saving);net.arc(src,k,e.saving);}
        }
        Int inf=total+Int(2*groups)*fee+Int(n)*tariff+1;
        std::array<bool,groups> alreadyL{},alreadyR{};
        for(u32 k=0;k<n;k++){
            u32 low=n+k,high=2*n+k;
            // Source side is zero. Enforce low <= take <= high.
            net.arc(k,low,inf);net.arc(high,k,inf);
            net.arc(low,high,tariff);
            if(fee){
                auto a=tree.site[k].a,b=tree.site[k].b;
                net.arc(k,A+a,inf);net.arc(B+b,k,inf);
                if(!alreadyL[a]){net.arc(A+a,t,fee);alreadyL[a]=true;}
                if(!alreadyR[b]){net.arc(s,B+b,fee);alreadyR[b]=true;}
            }
        }
        auto loss=net.solve(s,t);
        Code take(n);
        for(u32 k=0;k<n;k++)take[k]=u8(net.levels[k]==missing);
        auto out=expand(tree,std::move(take),tariff);
        require(value(tree,out,fee,tariff)==total-loss,"port objective check");
        return out;
    }
    Assignment solve(const Program& tree,const Config& cfg)const{
        if(cfg.method==0)return optimum(tree,cfg.fee,cfg.tariff);
        if(cfg.method==3||cfg.method==4)return expand(tree,tree.choose(cfg.method,cfg.fee),cfg.tariff);
        if(cfg.method==8)return {tree.best(cfg.fee),Code(tree.site.size())};
        return {tree.choose(cfg.method,cfg.fee),Code(tree.site.size())};
    }
};
struct Offset {
    u64 start=0,latest=0;bool warm=false;
    void append(Int x,Int anchor){
        latest=displace(x,anchor);
        if(!warm){warm=true;start=latest;}
    }
    Int predict(Int anchor,unsigned program)const{
        return !program?anchor:place(program==1?start:latest,anchor);
    }
};
struct Contracts {
    struct Score{Int plain=0,selective=0;};
    struct Pair{
        Score model[3]{};Offset memory;
        u32 observations=0;u8 kind=0;
    };
    std::unordered_map<u64,Pair> links;
    static u64 id(u32 here,u32 donor,unsigned side,u32 slot){
        return (u64(here)<<40)|(u64(donor)<<8)|(side<<7)|slot;
    }
    void record(u32 a,u32 b,unsigned side,u32 slot,Int x,Int anchor,Int cost,const Config& cfg){
        auto& e=links[id(a,b,side,slot)];e.observations++;
        for(unsigned j=0;j<=cfg.offset;j++){
            auto advantage=cost-charge(displace(x,e.memory.predict(anchor,j)));
            auto& s=e.model[j];
            s.plain+=advantage;s.selective+=std::max<Int>(0,advantage-cfg.toll);
        }
        e.memory.append(x,anchor);
    }
    void price(Program& tree,PortPlan& ports,const Config& cfg){
        for(auto& [key,e]:links){
            auto a=u32(key>>40),b=u32(key>>8),direction=unsigned((key>>7)&1);
            Int saving=0;
            for(unsigned j=0;j<=cfg.offset;j++){
                auto& t=e.model[j];
                if(t.plain>saving){saving=t.plain;e.kind=u8(j*2+1);}
                auto extra=t.selective-Int(e.observations)*cfg.flag;
                if(cfg.contract>1&&extra>saving){saving=extra;e.kind=u8(j*2+2);}
            }
            if(saving<=cfg.admission)e.kind=0;
            else{
                tree.credit(a,cfg.method==7?a:b,direction,saving-cfg.admission);
                ports.grant(a,b,direction,saving-cfg.admission);
            }
        }
    }
};
struct Tape{
    std::vector<u64> delta,plain;
    Buffer from,rules;
    u8 mode=0;
    size_t prefix=0,head=0;
    struct Descriptor{u8 option=255;Offset memory;};
    std::unordered_map<u64,Descriptor> stored;
    void observe(Descriptor& d,u8 option,bool substituted){
        if(d.option==255){d.option=option;rules.push_back(option);}
        if(option>0&&!(option&1))rules.push_back(u8(substituted));
    }
    u8 active(Descriptor& d){
        auto read=[&](u8 lim){
            require(head<rules.size(),"truncated rule");
            auto x=rules[head++];require(x<=lim,"unknown rule");return x;
        };
        if(d.option==255)d.option=read(6);
        auto k=d.option;if(!k)return 0;
        return (k&1)||read(1)?u8(1+(k-1)/2):0;
    }
};
struct Layout {
    Ledger& d;
    Config config;
    Program tree;
    Contracts contracts;
    std::array<Tape,space> tape;
    std::vector<std::vector<u32>> labels;
    Code chosen,extra_port;PortPlan ports;
    explicit Layout(Ledger& input,const Config& opt):d(input),config(opt){}
    void compile(){
        if(!d.num)return;
        unsigned n=d.dictionary.size();
        std::vector<u32> occurrences(n);for(auto k:d.labels)++occurrences[k];
        std::vector<std::pair<u32,u32>> rows;
        for(unsigned z=0;z<n;z++)if(occurrences[z]>=config.frequency&&!d.route[z].empty())rows.push_back({occurrences[z],z});
        std::sort(rows.begin(),rows.end(),std::greater<>());
        std::vector<bool> frequent(n);
        for(unsigned j=0;j<std::min<size_t>(rows.size(),config.quota);j++)frequent[rows[j].second]=true;
        std::unordered_map<u32,u32> shared;
        labels.resize(n);
        for(unsigned q=0;q<n;q++){
            auto& line=d.route[q];unsigned len=line.size();auto& instructions=labels[q];
            for(unsigned j=0;j<len;j++){
                unsigned role=line[j],back=len-j-1;
                u32 a=role,b=back;
                if(config.pairing==2){a=j;b=role;}
                if(config.pairing==3){a=j;b=back;}
                if(config.pairing==4){a=j;b=back*16+role%16;}
                if(config.pairing==5){a=role;b=j;}
                if(config.pairing==6){a=j;b=(role*7+back)%groups;}
                if(config.pairing==7){a=role;b=back*16+role%16;}
                require(a<groups&&b<groups,"lexical group");
                u32 site=tree.site.size();
                if(!frequent[q]){
                    auto [it,added]=shared.try_emplace(a*groups+b,site);
                    if(!added){instructions.push_back(it->second);continue;}
                }
                tree.site.push_back({a,b});instructions.push_back(site);
            }
        }
    }
    Code basis;
    void baseline(){
        basis.assign(tree.site.size(),u8(config.primary));
        if(config.primary<3||!d.num)return;
        struct Loss {Int site=0,column=0,zero=0;Int recent=0;};
        std::vector<Loss> scores(tree.site.size());
        std::array<u32,space> idx{};std::array<Int,space> prev{};
        for(auto z:d.labels)for(unsigned k=0;k<d.route[z].size();k++){
            auto p=d.route[z][k];auto v=Int(d.col[p].values[idx[p]++]);
            auto& y=scores[labels[z][k]];
            y.site+=charge(displace(v,y.recent));y.column+=charge(displace(v,prev[p]));
            y.zero+=charge(displace(v,0));y.recent=v;prev[p]=v;
        }
        for(unsigned j=0;j<scores.size();j++){
            auto y=scores[j];
            basis[j]=u8(y.column<y.site?1:0);
            if(config.primary==3&&y.zero+12<std::min(y.column,y.site))basis[j]=2;
        }
    }
    struct Mark{u32 k=missing;Int value=0;};
    struct Memo {u64 id=~u64(0);Mark mark;};
    // Data are traversed in physical occurrence order even when individual
    // streams are stored contiguously. A rejected contact still closes a gap.
    template<unsigned stage>void scan(){
        if(!d.num)return;
        std::array<Mark,groups> left{},right{};
        std::array<u32,space> cursors{};
        std::array<Int,space> lag{},before{};
        std::vector<Memo> words(32768);
        std::vector<Int> past(tree.site.size());
        if constexpr(stage==0)tree.resize();
        if constexpr(stage==1)for(unsigned j=0;j<d.num;j++){
            auto& t=tape[j];auto size=d.col[j].size();t.delta.resize(size);t.plain.resize(size);t.from.resize(size);
        }
        for(auto z:d.labels){
            auto& path=labels[z];auto& lanes=d.route[z];Mark anchor;
            for(unsigned j=0;j<lanes.size();j++){
                auto k=path[j],p=unsigned(lanes[j]);u32 i=cursors[p]++;
                auto& position=tree.site[k];auto l=left[position.a],r=right[position.b];
                auto& target=d.col[p].values[i];Int base=basis[k]==1?lag[p]:basis[k]==2?0:past[k];
                Int x=Int(target);
                auto id=u64(anchor.value)^(config.physics==6?0ull:u64(p)*13101047283211ull);
                auto& entry=words[(id*0x9e3779b97f4a7c15ull)>>49];
                Mark lookup{};if(j&&entry.id==id)lookup=entry.mark;
                if(config.physics==1||config.physics==3||config.physics==6)l=anchor;
                if(config.physics==2)r=anchor;
                if(config.physics>=3)r=lookup;
                if(config.physics==5){
                    auto projected=lag[p]+anchor.value-before[p];
                    l=projected>=0&&projected<Int(maxval)?Mark{anchor.k,projected}:Mark{};
                }
                if constexpr(stage==0){
                    auto cost=charge(displace(x,base));
                    auto add=[&](const Mark& a,unsigned side){
                        if(a.k==missing)return;
                        if(config.contract)contracts.record(k,a.k,side,p,x,a.value,cost,config);
                        else{
                            auto gain=cost-charge(displace(x,a.value))-config.toll;
                            tree.credit(k,config.method==7?k:a.k,side,gain);ports.grant(k,a.k,side,gain);
                        }
                    };
                    add(l,0);add(r,1);
                }else{
                    const auto& source=chosen[k]?r:l;auto& wire=tape[p];
                    bool allowed=source.k!=missing&&(config.method==7||extra_port[source.k]||chosen[k]==chosen[source.k])&&config.method!=5;
                    auto key=allowed?Contracts::id(k,source.k,chosen[k],p):0;
                    if constexpr(stage==1){
                        u64 own=displace(x,base);u8 active=0;u64 payload=own;
                        if(allowed){
                            auto& reg=wire.stored[key];
                            u8 option=config.contract?contracts.links.at(key).kind:2;
                            if(option){
                                unsigned program=(option-1)/2;
                                auto v=displace(x,reg.memory.predict(source.value,program));
                                if((option&1)||charge(own)>charge(v)+config.toll){active=u8(1+program);payload=v;}
                            }
                            if(config.emit&1)wire.observe(reg,option,active);
                            reg.memory.append(x,source.value);
                        }
                        if(i<config.trial)wire.prefix=wire.rules.size();
                        wire.delta[i]=payload;wire.from[i]=active;wire.plain[i]=own;
                    }else if(wire.mode){
                        if(allowed&&wire.mode>1){
                            auto& reg=wire.stored[key];
                            u8 program=wire.mode==3?wire.active(reg):wire.from[i];
                            auto guess=program?reg.memory.predict(source.value,program-1):base;
                            x=place(u64(x),guess);
                            reg.memory.append(x,source.value);
                        }else{
                            require(wire.mode!=2||wire.from[i]==0,"missing binding");
                            x=place(u64(x),base);
                        }
                        target=u64(x);
                    }
                }
                left[position.a]={k,x};right[position.b]={k,x};past[k]=x;
                before[p]=anchor.value;lag[p]=x;
                if(j)entry={id,{k,x}};
                anchor={k,x};
            }
        }
    }
    void write(Buffer& out){
        baseline();scan<0>();if(config.contract)contracts.price(tree,ports,config);
        auto picked=ports.solve(tree,config);
        chosen.swap(picked.take);extra_port.swap(picked.extra);scan<1>();
        for(unsigned j=0;j<chosen.size();j++)out.push_back(u8(chosen[j]+2*extra_port[j]));
        if(config.primary>=3)append(out,basis);
        for(unsigned j=0;j<d.num;j++){
            auto& c=d.col[j];auto& wire=tape[j];put_width(out,c);
            size_t normal=0;
            auto base=choose(c,config,&normal);
            auto n=std::min<size_t>(config.trial,c.size());
            Column sample;sample.row.resize(n);
            auto proposal=[&](const std::vector<u64>& values,size_t& cost){
                sample.values.assign(values.begin(),values.begin()+n);
                return choose(sample,config,&cost);
            };
            size_t extra=0;auto assign=proposal(wire.delta,extra);
            auto flags=View(wire.from).first(n);
            bool used=std::any_of(wire.from.begin(),wire.from.end(),[](auto v){return v!=0;});
            u8 kind=used?2:1;
            size_t tariff=used?estimate(flags):0;
            if(used&&(config.emit&1)){
                auto script=estimate(View(wire.rules).first(wire.prefix))+2;
                if(script<tariff){kind=3;tariff=script;}
            }
            extra+=tariff;
            if(used&&(config.emit&2)){
                size_t cost=0;auto self=proposal(wire.plain,cost);
                if(cost<extra){extra=cost;assign=self;kind=1;wire.delta.swap(wire.plain);}
            }
            bool use=config.method!=6&&(!config.filter||extra<normal);
            if(!use)kind=0;
            out.push_back(kind);
            if(kind==2)append(out,wire.from);
            if(kind==3){putnum(out,wire.rules.size());append(out,wire.rules);}
            if(use){
                c.values.swap(wire.delta);write_wire(out,c,assign,config);c.values.swap(wire.delta);
            }else write_wire(out,c,base,config);
        }
    }
    void read(Reader& rd){
        auto opts=rd.take(tree.site.size());chosen.assign(opts.begin(),opts.end());
        extra_port.reserve(chosen.size());
        for(auto& b:chosen){require(b<=3,"site choice");extra_port.push_back(b>>1);b&=1;}
        if(config.primary<3)basis.assign(chosen.size(),u8(config.primary));
        else{
            auto base=rd.take(chosen.size());basis.assign(base.begin(),base.end());
            for(auto b:basis)require(b<=2,"unknown default");
        }
        for(unsigned j=0;j<d.num;j++){
            auto& c=d.col[j];auto& w=tape[j];take_width(rd,c);
            auto kind=rd.get();require(kind<=3,"selection code");w.mode=kind;
            if(kind==3){
                auto rules=rd.take(rd.count(2*c.size()));w.rules.assign(rules.begin(),rules.end());
            }
            if(kind==2){
                auto flags=rd.take(c.size());w.from.assign(flags.begin(),flags.end());
                for(auto b:w.from)require(b<=3,"invalid branch");
            }
            read_wire(rd,c);
        }
        scan<2>();
        for(auto& t:tape)require(t.head==t.rules.size(),"rule suffix");
    }
};
inline Buffer forward(View raw,Config cfg){
    Buffer out;auto compact=pack_intervals(raw,out,cfg.intervals);if(!compact.empty())raw=View(compact);
    Civil wall;auto body=wall.prepare(raw,cfg.timeview);if(wall.marker)raw=View(body);
    Ledger d;d.take(raw,true,cfg.bundle,cfg.lex,cfg.hex,cfg.calendar);d.fold_stable(cfg.dormant);
    d.write(out,2,cfg.header,cfg.compete&1);
    out.push_back(cfg.roles);out.push_back(cfg.pairing);out.push_back(u8(cfg.physics+(cfg.method==7?8:0)));out.push_back(cfg.primary);putnum(out,cfg.frequency);putnum(out,cfg.quota);
    d.allocate(cfg.roles,false);
    wall.write(out);
    for(auto& c:wall.channel)if(c.size()){
        put_width(out,c);write_wire(out,c,choose(c,cfg),cfg);
    }
    Layout topo(d,cfg);topo.compile();topo.write(out);return out;
}
inline Buffer back(View bytes,size_t n){
    Reader rd{bytes};auto rle=rd.get();require(rle<=1,"bad RLE");View lens;auto size=n;
    if(rle){size=rd.count(n);lens=rd.take(rd.count(n));}
    Ledger d;d.read(rd,size);Config cfg;cfg.roles=rd.get();cfg.pairing=rd.get();cfg.physics=rd.get();if(cfg.physics&8){cfg.physics-=8;cfg.method=7;}cfg.primary=rd.get();require(cfg.physics<=6&&cfg.primary<=4,"operator");
    cfg.frequency=rd.count(10000000);cfg.quota=rd.count(4096);
    require(cfg.roles>0&&cfg.roles<=8&&cfg.pairing>=1&&cfg.pairing<=7,"group rules");
    d.allocate(cfg.roles,true);
    Civil wall;wall.read(rd,size,d.rows());
    for(auto& c:wall.channel)if(c.size()){take_width(rd,c);read_wire(rd,c);}
    Layout topo(d,cfg);topo.compile();topo.read(rd);rd.end();
    auto sparse=d.bytes(wall.rest);if(wall.marker)sparse=wall.restore(sparse,size);
    if(rle)return duplicate(sparse,lens,n);
    return sparse;
}
inline std::optional<Config> recognize(Key id){
    Config c;
    auto flag=[&](char x,unsigned& where){
        if(id.size()>=3&&id[0]==x&&id[1]>='0'&&id[1]<='9'&&id[2]=='_'){
            where=unsigned(id[1]-'0');id.remove_prefix(3);
        }
    };
    flag('m',c.compete);flag('o',c.offset);flag('w',c.emit);flag('a',c.contract);flag('e',c.flag);flag('v',c.physics);flag('q',c.primary);flag('t',c.timeview);flag('x',c.hex);flag('g',c.pairing);flag('r',c.roles);flag('d',c.toll);
    if(c.offset>2||c.contract>2||c.physics>6||c.primary>4||c.pairing<1||c.pairing>7||c.roles<1||c.roles>8||c.hex>7)return {};
    if(id=="rigid"){c.method=8;return c;}
    if(id=="cheap"){c.tariff=4;return c;}
    if(id=="sparse"){c.tariff=128;return c;}
    if(id=="unpaid"){c.tariff=0;return c;}
    if(id=="bind")return c;
    if(id=="left")c.method=1;
    else if(id=="right")c.method=2;
    else if(id=="solo")c.method=3;
    else if(id=="icm")c.method=4;
    else if(id=="private")c.method=5;
    else if(id=="raw")c.method=6;
    else if(id=="onesided")c.method=7;
    else if(id=="force")c.filter=false;
    else if(id=="free")c.fee=0;
    else if(id=="costly")c.fee=256;
    else if(id=="rare"){c.frequency=4;c.quota=768;}
    else if(id=="narrow"){c.frequency=128;c.quota=64;}
    else return {};
    return c;
}
}

namespace logs {
inline Buffer calibrated(View v){
    lzma_options_lzma p;
    require(!lzma_lzma_preset(&p,3),"preset");
    p.lc=2;p.lp=0;p.pb=0;p.mode=LZMA_MODE_NORMAL;
    p.depth=16;p.nice_len=48;p.mf=LZMA_MF_BT3;
    lzma_filter f[2]={{LZMA_FILTER_LZMA2,&p},{LZMA_VLI_UNKNOWN,nullptr}};
    Buffer out(lzma_stream_buffer_bound(v.size()));size_t n=0;
    auto rc=lzma_stream_buffer_encode(f,LZMA_CHECK_CRC64,nullptr,v.data(),v.size(),out.data(),&n,out.size());
    require(rc==LZMA_OK,"XZ backend");out.resize(n);
    return out;
}
inline std::optional<Encoded> variant(Key id,View raw){
    bool alt=id.starts_with("z_");if(alt)id.remove_prefix(2);
    if(id=="matched")return Encoded{2,calibrated(raw)};
    auto c=binding::recognize(id);if(!c)return {};
    auto input=binding::forward(raw,*c);
    if(alt)return Encoded{binding::type_z,zpack(input,9)};
    Buffer b;putnum(b,input.size());append(b,calibrated(input));
    return Encoded{binding::type_x,std::move(b)};
}
inline Buffer inverse(u8 method,View coded,size_t raw){
    if(method==binding::type_z)return binding::back(zexpand(coded,limit),raw);
    require(method==binding::type_x,"wrong program frame");
    Reader rd{coded};size_t n=rd.count(limit);
    auto original=xunpack(rd.take(rd.left()),n);
    return binding::back(original,raw);
}
}
