from __future__ import annotations

def source(value: str) -> str:
    lines = value.splitlines()
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    base_indent = len(lines[0]) - len(lines[0].lstrip(" ")) if lines else 0
    normalized = [
        line[base_indent:] if len(line) >= base_indent else line.lstrip(" ")
        for line in lines
    ]
    program = "\n".join(normalized).rstrip()
    program = program.replace("'\n'", "'\\n'").replace('"\n"', '"\\n"')
    return program + "\n"


PROGRAMS: dict[str, str] = {
    "array": source("""
        #include <array>
        #include <iostream>
        using namespace std;

        int main() {
            array<int, 6> data{3, 7, 12, 18, 25, 0};
            int size = 5, index = 2, value = 42;
            for (int i = size; i > index; --i) data[i] = data[i - 1];
            data[index] = value;
            ++size;
            for (int i = 0; i < size; ++i) cout << data[i] << ' ';
            cout << '\n';
        }
    """),
    "vector": source("""
        #include <algorithm>
        #include <iostream>
        #include <vector>
        using namespace std;

        int main() {
            vector<int> values{3, 7, 12, 18, 25};
            values.insert(values.begin() + 2, 42);
            auto found = find(values.begin(), values.end(), 12);
            if (found != values.end()) values.erase(found);
            for (int value : values) cout << value << ' ';
            cout << '\n';
        }
    """),
    "singly_linked_list": source("""
        #include <iostream>
        using namespace std;

        struct Node { int value; Node* next; Node(int v) : value(v), next(nullptr) {} };

        void push_front(Node*& head, int value) {
            Node* node = new Node(value);
            node->next = head;
            head = node;
        }

        bool contains(Node* head, int target) {
            for (; head; head = head->next) if (head->value == target) return true;
            return false;
        }

        int main() {
            Node* head = nullptr;
            push_front(head, 25); push_front(head, 12); push_front(head, 7);
            cout << boolalpha << contains(head, 12) << '\n';
            while (head) { Node* old = head; head = head->next; delete old; }
        }
    """),
    "doubly_linked_list": source("""
        #include <iostream>
        using namespace std;

        struct Node {
            int value; Node* previous; Node* next;
            Node(int v) : value(v), previous(nullptr), next(nullptr) {}
        };

        void insert_after(Node* current, int value) {
            Node* node = new Node(value);
            node->next = current->next;
            node->previous = current;
            if (current->next) current->next->previous = node;
            current->next = node;
        }

        int main() {
            Node* first = new Node(3);
            Node* second = new Node(12);
            first->next = second; second->previous = first;
            insert_after(first, 7);
            for (Node* p = first; p; p = p->next) cout << p->value << ' ';
            cout << '\n';
            while (first) { Node* old = first; first = first->next; delete old; }
        }
    """),
    "circular_list": source("""
        #include <iostream>
        using namespace std;

        struct Node { int value; Node* next; Node(int v) : value(v), next(this) {} };

        void insert_after(Node* current, int value) {
            Node* node = new Node(value);
            node->next = current->next;
            current->next = node;
        }

        int main() {
            Node* head = new Node(3);
            insert_after(head, 7); insert_after(head->next, 12);
            Node* p = head;
            do { cout << p->value << ' '; p = p->next; } while (p != head);
            cout << '\n';
            Node* first = head->next;
            while (first != head) { Node* old = first; first = first->next; delete old; }
            delete head;
        }
    """),
    "stack": source("""
        #include <iostream>
        #include <stack>
        using namespace std;

        int main() {
            stack<int> values;
            values.push(3); values.push(7); values.push(12);
            cout << "top before pop=" << values.top() << '\n';
            values.pop();
            cout << "top after pop=" << values.top() << '\n';
        }
    """),
    "queue": source("""
        #include <iostream>
        #include <queue>
        using namespace std;

        int main() {
            queue<string> jobs;
            jobs.push("parse"); jobs.push("compile"); jobs.push("test");
            while (!jobs.empty()) {
                cout << jobs.front() << '\n';
                jobs.pop();
            }
        }
    """),
    "deque": source("""
        #include <deque>
        #include <iostream>
        using namespace std;

        int main() {
            deque<int> values{7, 12};
            values.push_front(3);
            values.push_back(18);
            cout << values.front() << ' ' << values.back() << '\n';
            values.pop_front();
            values.pop_back();
        }
    """),
    "hash_set": source("""
        #include <iostream>
        #include <unordered_set>
        using namespace std;

        int main() {
            unordered_set<int> seen{3, 7, 12};
            bool inserted = seen.insert(7).second;
            cout << boolalpha << "duplicate accepted=" << inserted << '\n';
            cout << "contains 12=" << (seen.find(12) != seen.end()) << '\n';
        }
    """),
    "hash_map": source("""
        #include <iostream>
        #include <string>
        #include <unordered_map>
        using namespace std;

        int main() {
            unordered_map<string, int> frequency;
            for (const string word : {"red", "blue", "red"}) ++frequency[word];
            cout << "red=" << frequency["red"] << '\n';
        }
    """),
    "hash_table": source("""
        #include <iostream>
        #include <list>
        #include <vector>
        using namespace std;

        int main() {
            vector<list<int>> buckets(8);
            auto insert = [&](int key) { buckets[key % buckets.size()].push_back(key); };
            insert(3); insert(11); insert(19);
            for (int key : buckets[3]) cout << key << ' ';
            cout << '\n';
        }
    """),
    "binary_tree": source("""
        #include <iostream>
        using namespace std;

        struct Node {
            int value; Node* left; Node* right;
            Node(int v) : value(v), left(nullptr), right(nullptr) {}
        };

        void inorder(Node* node) {
            if (!node) return;
            inorder(node->left);
            cout << node->value << ' ';
            inorder(node->right);
        }

        int main() {
            Node* root = new Node(7);
            root->left = new Node(3); root->right = new Node(12);
            inorder(root); cout << '\n';
            delete root->left; delete root->right; delete root;
        }
    """),
    "bst": source("""
        #include <iostream>
        using namespace std;

        struct Node { int key; Node *left, *right; Node(int k):key(k),left(nullptr),right(nullptr){} };

        Node* insert(Node* node, int key) {
            if (!node) return new Node(key);
            if (key < node->key) node->left = insert(node->left, key);
            else if (key > node->key) node->right = insert(node->right, key);
            return node;
        }

        bool contains(Node* node, int key) {
            if (!node) return false;
            if (key == node->key) return true;
            return key < node->key ? contains(node->left, key) : contains(node->right, key);
        }

        int main() {
            Node* root = nullptr;
            for (int key : {7, 3, 12, 1, 9}) root = insert(root, key);
            cout << boolalpha << contains(root, 9) << '\n';
        }
    """),
    "avl": source("""
        #include <algorithm>
        #include <iostream>
        using namespace std;

        struct Node { int key, height; Node *left, *right; Node(int k):key(k),height(1),left(nullptr),right(nullptr){} };
        int height(Node* n) { return n ? n->height : 0; }
        void refresh(Node* n) { n->height = 1 + max(height(n->left), height(n->right)); }
        Node* rotate_right(Node* y) { Node* x=y->left; y->left=x->right; x->right=y; refresh(y); refresh(x); return x; }
        Node* rotate_left(Node* x) { Node* y=x->right; x->right=y->left; y->left=x; refresh(x); refresh(y); return y; }
        Node* insert(Node* n, int key) {
            if (!n) return new Node(key);
            if (key < n->key) n->left=insert(n->left,key); else n->right=insert(n->right,key);
            refresh(n);
            int balance=height(n->left)-height(n->right);
            if (balance > 1 && key < n->left->key) return rotate_right(n);
            if (balance < -1 && key > n->right->key) return rotate_left(n);
            if (balance > 1 && key > n->left->key) { n->left=rotate_left(n->left); return rotate_right(n); }
            if (balance < -1 && key < n->right->key) { n->right=rotate_right(n->right); return rotate_left(n); }
            return n;
        }
        int main() {
            Node* root=nullptr;
            for (int key : {10,20,30}) root=insert(root,key);
            cout << "root=" << root->key << " height=" << root->height << '\n';
        }
    """),
    "heap": source("""
        #include <iostream>
        #include <queue>
        #include <vector>
        using namespace std;

        int main() {
            priority_queue<int, vector<int>, greater<int>> heap;
            for (int value : {12, 3, 18, 7}) heap.push(value);
            while (!heap.empty()) { cout << heap.top() << ' '; heap.pop(); }
            cout << '\n';
        }
    """),
    "trie": source("""
        #include <array>
        #include <iostream>
        #include <string>
        using namespace std;

        struct Node { array<Node*,26> next{}; bool terminal=false; };
        void insert(Node* root, const string& word) {
            for (char c:word) { int i=c-'a'; if (!root->next[i]) root->next[i]=new Node; root=root->next[i]; }
            root->terminal=true;
        }
        bool contains(Node* root,const string& word) {
            for (char c:word) { int i=c-'a'; if (!root->next[i]) return false; root=root->next[i]; }
            return root->terminal;
        }
        int main() { Node root; insert(&root,"car"); insert(&root,"cart"); cout << boolalpha << contains(&root,"car") << '\n'; }
    """),
    "graph_list": source("""
        #include <iostream>
        #include <vector>
        using namespace std;

        int main() {
            vector<vector<int>> graph(5);
            auto edge=[&](int a,int b){ graph[a].push_back(b); graph[b].push_back(a); };
            edge(0,1); edge(1,2); edge(0,3); edge(3,4);
            for (int i=0;i<5;++i) { cout<<i<<": "; for(int v:graph[i]) cout<<v<<' '; cout<<'\n'; }
        }
    """),
    "graph_matrix": source("""
        #include <iostream>
        #include <vector>
        using namespace std;

        int main() {
            const int n=4; vector<vector<int>> matrix(n,vector<int>(n));
            matrix[0][1]=matrix[1][0]=1; matrix[1][2]=matrix[2][1]=1;
            cout << "edge 0-1? " << matrix[0][1] << '\n';
        }
    """),
    "bfs": source("""
        #include <iostream>
        #include <queue>
        #include <vector>
        using namespace std;

        int main() {
            vector<vector<int>> graph={{1,3},{0,2},{1},{0,4},{3}};
            vector<bool> seen(graph.size()); queue<int> work;
            work.push(0); seen[0]=true;
            while(!work.empty()){ int v=work.front(); work.pop(); cout<<v<<' ';
                for(int n:graph[v]) if(!seen[n]){seen[n]=true; work.push(n);} }
            cout << '\n';
        }
    """),
    "dfs": source("""
        #include <iostream>
        #include <vector>
        using namespace std;

        void visit(const vector<vector<int>>& graph, int v, vector<bool>& seen) {
            seen[v]=true; cout<<v<<' ';
            for(int n:graph[v]) if(!seen[n]) visit(graph,n,seen);
        }

        int main() {
            vector<vector<int>> graph={{1,3},{0,2},{1},{0,4},{3}};
            vector<bool> seen(graph.size()); visit(graph,0,seen); cout<<'\n';
        }
    """),
    "segment_tree": source("""
        #include <iostream>
        #include <vector>
        using namespace std;

        void build(vector<int>& tree,const vector<int>& a,int node,int left,int right) {
            if(left==right){tree[node]=a[left]; return;}
            int mid=(left+right)/2; build(tree,a,node*2,left,mid); build(tree,a,node*2+1,mid+1,right);
            tree[node]=tree[node*2]+tree[node*2+1];
        }
        int main() { vector<int> a{3,7,12,18}; vector<int> tree(a.size()*4); build(tree,a,1,0,a.size()-1);
            cout << "total=" << tree[1] << '\n'; }
    """),
    "fenwick_tree": source("""
        #include <iostream>
        #include <vector>
        using namespace std;

        struct Fenwick {
            vector<int> bit; explicit Fenwick(int n):bit(n+1){}
            void add(int i,int delta){ for(++i;i<(int)bit.size();i+=i&-i) bit[i]+=delta; }
            int prefix(int i){ int total=0; for(++i;i>0;i-=i&-i) total+=bit[i]; return total; }
        };
        int main(){ Fenwick f(5); for(int i=0;i<5;++i) f.add(i,i+1);
            cout<<"prefix[3]="<<f.prefix(3)<<'\n'; }
    """),
    "union_find": source("""
        #include <iostream>
        #include <numeric>
        #include <vector>
        using namespace std;

        struct UnionFind {
            vector<int> parent;
            explicit UnionFind(int n):parent(n){iota(parent.begin(),parent.end(),0);}
            int find(int x){ return parent[x]==x ? x : parent[x]=find(parent[x]); }
            void unite(int a,int b){ a=find(a); b=find(b); if(a!=b) parent[b]=a; }
        };
        int main(){ UnionFind sets(6); sets.unite(0,1); sets.unite(1,4);
            cout << boolalpha << (sets.find(0)==sets.find(4)) << '\n'; }
    """),
    "bloom_filter": source("""
        #include <iostream>
        #include <string>
        #include <vector>
        using namespace std;

        struct Bloom {
            vector<bool> bits;
            explicit Bloom(size_t n):bits(n){}
            size_t h1(const string& s) const { size_t h=0; for(char c:s) h=h*31+c; return h%bits.size(); }
            size_t h2(const string& s) const { size_t h=0; for(char c:s) h=h*131+c; return h%bits.size(); }
            void insert(const string& s){ bits[h1(s)]=true; bits[h2(s)]=true; }
            bool maybe_contains(const string& s) const { return bits[h1(s)] && bits[h2(s)]; }
        };
        int main(){ Bloom filter(64); filter.insert("approved"); cout<<boolalpha<<filter.maybe_contains("approved")<<'\n'; }
    """),
    "skip_list": source("""
        #include <cstdlib>
        #include <iostream>
        #include <vector>
        using namespace std;

        struct Node { int key; vector<Node*> next; Node(int k,int level):key(k),next(level,nullptr){} };
        struct SkipList {
            Node* head;
            explicit SkipList():head(new Node(-1,4)){}
            void insert(int key){
                int level=rand()%3+1; Node* node=new Node(key,level); Node* current=head;
                for(int i=level-1;i>=0;--i){ while(current->next[i]&&current->next[i]->key<key) current=current->next[i];
                    node->next[i]=current->next[i]; current->next[i]=node; }
            }
            bool contains(int key) const { Node* current=head;
                for(int i=head->next.size()-1;i>=0;--i) while(current->next[i]&&current->next[i]->key<key) current=current->next[i];
                return current->next[0]&&current->next[0]->key==key; }
        };
        int main(){ SkipList list; list.insert(3); list.insert(12); list.insert(7);
            cout<<boolalpha<<list.contains(7)<<'\n'; }
    """),
}


def complete_program(structure_id: str) -> str:
    try:
        return PROGRAMS[structure_id]
    except KeyError as exc:
        raise ValueError(f"No complete program is available for {structure_id!r}") from exc


def line_numbered(program: str) -> str:
    return "\n".join(f"{number:>4} | {line}" for number, line in enumerate(program.splitlines(), 1))
