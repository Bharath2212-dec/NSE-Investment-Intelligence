// C++20 price-time-priority LOB prototype. 400ns is a measured target, not a guarantee.
#include <algorithm>
#include <chrono>
#include <cstdint>
#include <functional>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
enum class Side{Buy,Sell};
struct Order{std::uint64_t id;Side side;std::int64_t price;std::uint64_t qty;};
struct Level{std::vector<Order> fifo;};
class Book{
 std::map<std::int64_t,Level,std::greater<>> bids_;std::map<std::int64_t,Level> asks_;std::unordered_map<std::uint64_t,std::pair<Side,std::int64_t>> index_;
public:
 std::uint64_t submit(Order o){if(!o.id||!o.qty||o.price<=0||index_.contains(o.id))throw std::invalid_argument("invalid order");auto& opp=o.side==Side::Buy?asks_:bids_;while(o.qty&&!opp.empty()){auto it=opp.begin();bool cross=o.side==Side::Buy?o.price>=it->first:o.price<=it->first;if(!cross)break;auto&q=it->second.fifo;while(o.qty&&!q.empty()){auto&r=q.front();auto n=std::min(o.qty,r.qty);o.qty-=n;r.qty-=n;if(!r.qty){index_.erase(r.id);q.erase(q.begin());}}if(q.empty())opp.erase(it);}if(o.qty){auto&same=o.side==Side::Buy?bids_:asks_;same[o.price].fifo.push_back(o);index_[o.id]={o.side,o.price};}return o.qty;}
 bool cancel(std::uint64_t id){auto x=index_.find(id);if(x==index_.end())return false;auto&levels=x->second.first==Side::Buy?bids_:asks_;auto it=levels.find(x->second.second);if(it==levels.end())return false;auto&q=it->second.fifo;auto p=std::find_if(q.begin(),q.end(),[&](const Order&o){return o.id==id;});if(p==q.end())return false;q.erase(p);index_.erase(x);if(q.empty())levels.erase(it);return true;}
 std::size_t open_orders()const{return index_.size();}
};
int main(int argc,char**argv){std::uint64_t n=argc>1?std::stoull(argv[1]):1000000;Book b;auto t=std::chrono::steady_clock::now();for(std::uint64_t i=1;i<=n;++i)b.submit({i,Side::Buy,10000+static_cast<std::int64_t>(i%10),1});auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-t).count();std::cout<<"orders="<<n<<" ns_per_submit="<<double(ns)/n<<" open="<<b.open_orders()<<"\n";}
