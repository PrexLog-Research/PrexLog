// Deterministic tariff crossover on finite weight systems. No log scores.
#include "../variants/binding.hpp"
#include <iostream>
using namespace logs;
using namespace logs::binding;
int main(){
    std::cout<<"receivers,gain,fee,price,rigid,after_expansion,local,optimal,margin,duals\n";
    for(unsigned m=1;m<=6;m++)for(Int b=1;b<=64;b++)for(Int f:{0,24,64})for(Int price:{0,4,24,128}){
        Program tree;PortPlan net;
        for(unsigned j=0;j<=m;j++)tree.site.push_back({0,0});
        tree.resize();
        auto reward=[&](unsigned j,unsigned k,unsigned side,Int w){
            net.grant(j,k,side,w);
            tree.credit(j,k,side,w);
        };
        reward(0,0,1,1024);
        for(unsigned j=1;j<=m;j++){
            reward(j,j,1,8);
            reward(j,0,0,b);
        }
        auto fixed=tree.best(f);
        auto rigid=tree.utility(fixed,f);
        auto fit=net.optimum(tree,f,price);
        auto get=[&](const PortPlan::Assignment& a){return net.value(tree,a,f,price);};
        auto joint=get(fit);
        auto dual=std::count(fit.extra.begin(),fit.extra.end(),1);
        auto post=get(net.expand(tree,fixed,price));
        auto local=get(net.expand(tree,tree.choose(4,f),price));
        Int margin=Int(m)*(b-8)-price-f;
        require(rigid==1024+8*Int(m)-f&&local==rigid&&post==rigid,"sequential optimum");
        require(joint==rigid+std::max<Int>(0,margin),"joint optimum");
        if(margin!=0)require(dual==(margin>0),"fee threshold");
        std::cout<<m<<','<<b<<','<<f<<','<<price<<','<<rigid<<','<<post<<','<<local<<','<<joint<<','<<margin<<','<<dual<<'\n';
    }
}
