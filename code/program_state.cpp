// Read state sizes at the monotone rule dictionaries' high-water mark.
// Decoder routines come directly from the locked study. No estimated
// byte multiplier is applied to a container size.
// With the argument `options`, four columns follow the original ones. They split the entries without a declared
// rule by channel format: entries with code zero in rule format, entries of channels in choice format, and the
// symbols of these channels that name a reference and their number in total.
#define VARIANT "variants/binding.hpp"
#define main frozen_diagnostic
#include "chunkio.cpp"
#undef main
namespace tally {
using namespace logs::binding;
struct Totals{
    u64 records=0,channels=0,selected=0,entries=0,buckets=0,first=0,last=0,copy=0,implicit=0;
    u64 zero=0,choice=0,substitutions=0,values=0;
    void dump(const std::string& k,unsigned j,size_t n,bool options)const{
        std::cout<<k<<','<<j<<','<<n;
        for(auto x:{records,channels,selected,entries,buckets,first,last,copy,implicit})std::cout<<','<<x;
        if(options)for(auto x:{zero,choice,substitutions,values})std::cout<<','<<x;
        std::cout<<"\n";
    }
};
Totals inspect(View frame,View raw){
    Reader f{frame};auto len=f.count(limit);auto data=xunpack(f.take(f.left()),len);
    Reader rd{data};auto rle=rd.get();require(rle<=1,"run marker");auto n=raw.size();View lens;
    if(rle){n=rd.count(n);lens=rd.take(rd.count(n));}
    Ledger d;d.read(rd,n);
    Config cfg;
    require(rd.get()==cfg.roles&&rd.get()==cfg.pairing,"profile");u8 code=rd.get();
    if(code&8){cfg.method=7;code-=8;}
    require(code==cfg.physics&&rd.get()==cfg.primary,"profile");
    require(rd.num()==cfg.frequency&&rd.num()==cfg.quota,"clause count");
    d.allocate(cfg.roles,true);Civil wall;wall.read(rd,n,d.rows());
    for(auto& c:wall.channel)if(c.size()){take_width(rd,c);read_wire(rd,c);}
    Layout original(d,cfg);original.compile();original.read(rd);rd.end();
    auto bytes=d.bytes(wall.rest);if(wall.marker)bytes=wall.restore(bytes,n);
    if(rle)bytes=duplicate(bytes,lens,raw.size());
    require(std::equal(bytes.begin(),bytes.end(),raw.begin(),raw.end()),"restored frame");
    Totals out;out.records=d.rows();out.channels=d.num;
    for(unsigned j=0;j<d.num;j++){
        auto& w=original.tape[j];out.selected+=w.mode>=2;
        // After Layout::read, a rule channel (mode 3) holds options 0 to 6 and a choice channel (mode 2) the initial 255.
        require(w.stored.empty()||w.mode==2||w.mode==3,"entries outside a reference channel");
        if(w.mode==2){out.values+=w.from.size();for(auto symbol:w.from)out.substitutions+=symbol!=0;}
        if(!w.stored.empty()){
            out.entries+=w.stored.size();out.buckets+=w.stored.bucket_count();
            for(auto const& pair:w.stored){
                auto opt=pair.second.option;
                require(w.mode==3?opt<=6:opt==255,"option outside its format");
                out.zero+=opt==0;out.choice+=opt==255;
                if(opt==1||opt==2)out.copy++;
                else if(opt==3||opt==4)out.first++;
                else if(opt==5||opt==6)out.last++;
                else out.implicit++;
            }
        }
    }
    require(out.copy+out.first+out.last+out.implicit==out.entries&&out.zero+out.choice==out.implicit,"entry census");
    return out;
}
void census(fs::path files,fs::path input,unsigned workers,bool options){
    Mapped src(input);
    auto stream=src.bytes();
    Mapped top(files/slot(0,true));
    unsigned n=unpack_meta(top.bytes()).parts;
    std::vector<size_t> offsets{0};
    for(unsigned j=0;j<n;j++){
        Mapped data(files/slot(j,true));auto info=unpack_meta(data.bytes());
        require(info.index==j&&info.parts==n&&info.method==type_x,"frame profile");
        offsets.push_back(offsets.back()+info.size);
    }
    require(stream.size()==offsets.back(),"file");
    std::vector<Totals> result(n);
    execute(workers,n,[&](size_t j){
        Mapped data(files/slot(j,true));
        Reader rd{data.bytes().subspan(header)};

        auto reference=stream.subspan(offsets[j],offsets[j+1]-offsets[j]);
        result[j]=inspect(rd.b,reference);

        drop_pages(reference);
    });
    for(size_t i=0;i<n;i++)result[i].dump(input.stem().string(),i,offsets[i+1]-offsets[i],options);
}
}
int main(int argc,char**argv){
    try{
        bool options=argc==6&&std::string(argv[5])=="options";
        require(argc==5||options,"archive-tree source project workers [options]");
        std::string key=argv[3];
        tally::census(fs::path(argv[1])/key/"frames",fs::path(argv[2])/key/(key+".log"),positive(argv[4],8),options);
        return 0;
    }catch(const std::exception& e){std::cerr<<"account "<<e.what()<<"\n";return 1;}
}
