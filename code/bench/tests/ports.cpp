#include "../variants/binding.hpp"
#include <random>
#include <iostream>
using namespace logs;
using namespace logs::binding;
int main(){
    std::mt19937_64 gen(587913);
    size_t oracle=0,lines=0,words=0,duals=0,shared=0;
    for(unsigned trial=0;trial<330;trial++){
        auto n=1+gen()%7;
        Program g;PortPlan p;
        for(unsigned i=0;i<n;i++)g.site.push_back({u32(gen()%4),u32(gen()%3)});
        g.resize();
        for(unsigned j=0;j<2*n*n+5;j++){
            auto a=gen()%n,b=gen()%n,dir=gen()%2;Int amount=Int(gen()%65)-5;
            p.grant(a,b,dir,amount);g.credit(a,b,dir,amount);
        }
        Int fee=trial%5?gen()%100:0;
        Int tariff=trial%7?gen()%93:0;
        auto best=p.optimum(g,fee,tariff);auto target=p.value(g,best,fee,tariff);
        auto none=p.optimum(g,fee,0);auto rigid=p.optimum(g,fee,100000);
        duals+=std::count(best.extra.begin(),best.extra.end(),1);
        shared+=std::count(rigid.extra.begin(),rigid.extra.end(),1);
        require(p.value(g,rigid,fee,100000)==g.utility(g.best(fee),fee),"rigid optimum");
        require(p.value(g,none,fee,0)>=target&&target>=p.value(g,rigid,fee,100000),"nested feasible sets");
        Int optimum=-(1ll<<61);
        for(u32 mask=0;mask<(1u<<(2*n));mask++){
            PortPlan::Assignment step{Code(n),Code(n)};
            for(u32 i=0;i<n;i++){
                step.take[i]=(mask>>i)&1;step.extra[i]=(mask>>(i+n))&1;
            }
            auto got=p.value(g,step,fee,tariff);
            optimum=std::max(optimum,got);
            if(!(mask>>n)){
                auto z=p.expand(g,step.take,tariff);
                require(p.value(g,z,fee,tariff)>=got,"expand");
                require(got==g.utility(step.take,fee),"agree");
            }
            oracle++;
        }
        require(target==optimum,"two-port cut");
    }
    require(!shared&&duals,"active dual sites");
    for(unsigned trial=0;trial<960;trial++){
        Program g;PortPlan p;Contracts c;Config cfg;g.site={{0,1},{1,3},{1,4}};g.resize();
        cfg.offset=trial%3;cfg.contract=1+trial%2;
        auto n=1+gen()%107;
        std::vector<std::pair<Int,Int>> observations;
        Int saved[6]{};
        for(unsigned i=0;i<n;i++){
            Int y=gen()%maxval;Int x=trial%4==0?y:trial%4==1?Int((y+31)%maxval):trial%4==2?Int((y+i+1)%maxval):Int(gen()%maxval);
            Int base=charge(displace(x,0));
            c.record(2,0,1,5,x,y,base,cfg);
            for(unsigned j=0;j<=cfg.offset;j++){
                auto prev=j==1?0:observations.size()-1;
                auto v=y;
                if(j&&i){auto [u,a]=observations[prev];v=(y+u-a+Int(maxval))%Int(maxval);}
                auto d=base-charge(displace(x,v));
                saved[2*j]+=d;
                saved[2*j+1]+=std::max<Int>(0,d-cfg.toll)-cfg.flag;
            }
            observations.emplace_back(x,y);
            lines++;
        }
        c.price(g,p,cfg);
        Int known=0;
        for(u32 j=0;j<=cfg.offset;j++){
            known=std::max(known,saved[2*j]);
            if(cfg.contract>1)known=std::max(known,saved[2*j+1]);
        }
        known=std::max<Int>(0,known-cfg.admission);
        require((p.edges.empty()?0:p.edges.at(0).saving)==known&&p.edges.size()<=1,"independent program price");
    }
    for(unsigned n:{0,1,11,257,2047,65536,114311})for(unsigned mode=0;mode<6;mode++){
        Buffer bytes(n);
        for(unsigned j=0;j<n;j++)bytes[j]=mode==0?0:mode==1?255:mode==2?u8(gen()):mode==3?u8(j%17):mode==4?u8(gen()%3):u8((j/147)%50);
        auto x=Nibble::compress(bytes);
        Buffer a;putnum(a,n);putnum(a,x.size());append(a,x);Reader r{a};
        require(Nibble::decode(r)==bytes,"nibble inverse");r.end();words+=n;
    }
    std::cout<<"PASS "<<oracle<<" exhaustive port assignments, "<<duals<<" dual sites, "<<lines<<" priced contacts, "<<words<<" byte inversions\n";
}
