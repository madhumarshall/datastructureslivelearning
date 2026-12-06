from __future__ import annotations

from programs.catalog import source


JAVA_PROGRAMS: dict[str, str] = {
    "array": source("""
        import java.util.Arrays;
        class Main {
            public static void main(String[] args) {
                int[] values = {3, 7, 12, 18, 25, 0};
                for (int i = 5; i > 2; --i) values[i] = values[i - 1];
                values[2] = 42;
                System.out.println(Arrays.toString(values));
            }
        }
    """),
    "vector": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                ArrayList<Integer> values = new ArrayList<>(List.of(3, 7, 12, 18, 25));
                values.add(2, 42);
                values.remove(Integer.valueOf(12));
                System.out.println(values);
            }
        }
    """),
    "singly_linked_list": source("""
        class Main {
            static class Node { int value; Node next; Node(int value) { this.value = value; } }
            static Node pushFront(Node head, int value) {
                Node node = new Node(value); node.next = head; return node;
            }
            static boolean contains(Node head, int target) {
                for (; head != null; head = head.next) if (head.value == target) return true;
                return false;
            }
            public static void main(String[] args) {
                Node head = pushFront(pushFront(pushFront(null, 25), 12), 7);
                System.out.println(contains(head, 12));
            }
        }
    """),
    "doubly_linked_list": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                LinkedList<Integer> values = new LinkedList<>(List.of(3, 7, 12));
                values.addFirst(1); values.addLast(18);
                System.out.println(values);
                System.out.println(values.getFirst() + " " + values.getLast());
            }
        }
    """),
    "circular_list": source("""
        class Main {
            static class Node { int value; Node next; Node(int value) { this.value = value; } }
            public static void main(String[] args) {
                Node head = new Node(3), second = new Node(7), third = new Node(12);
                head.next = second; second.next = third; third.next = head;
                Node current = head;
                do { System.out.print(current.value + " "); current = current.next; } while (current != head);
                System.out.println();
            }
        }
    """),
    "stack": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                ArrayDeque<Integer> stack = new ArrayDeque<>();
                stack.push(3); stack.push(7); stack.push(12);
                System.out.println(stack.peek());
                stack.pop();
                System.out.println(stack.peek());
            }
        }
    """),
    "queue": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                Queue<String> jobs = new ArrayDeque<>();
                jobs.add("parse"); jobs.add("compile"); jobs.add("test");
                while (!jobs.isEmpty()) System.out.println(jobs.remove());
            }
        }
    """),
    "deque": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                Deque<Integer> values = new ArrayDeque<>(List.of(7, 12));
                values.addFirst(3); values.addLast(18);
                System.out.println(values.getFirst() + " " + values.getLast());
            }
        }
    """),
    "hash_set": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                HashSet<Integer> seen = new HashSet<>(List.of(3, 7, 12));
                System.out.println("duplicate added=" + seen.add(7));
                System.out.println(seen.contains(12));
            }
        }
    """),
    "hash_map": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                Map<String, Integer> frequency = new HashMap<>();
                for (String word : List.of("red", "blue", "red"))
                    frequency.merge(word, 1, Integer::sum);
                System.out.println("red=" + frequency.get("red"));
            }
        }
    """),
    "hash_table": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                List<List<Integer>> buckets = new ArrayList<>();
                for (int i = 0; i < 8; ++i) buckets.add(new ArrayList<>());
                for (int key : List.of(3, 11, 19)) buckets.get(key % 8).add(key);
                System.out.println(buckets.get(3));
            }
        }
    """),
    "binary_tree": source("""
        class Main {
            static class Node { int value; Node left, right; Node(int value){this.value=value;} }
            static void inorder(Node node) {
                if (node == null) return;
                inorder(node.left); System.out.print(node.value + " "); inorder(node.right);
            }
            public static void main(String[] args) {
                Node root = new Node(7); root.left = new Node(3); root.right = new Node(12);
                inorder(root); System.out.println();
            }
        }
    """),
    "bst": source("""
        class Main {
            static class Node { int key; Node left, right; Node(int key){this.key=key;} }
            static Node insert(Node node, int key) {
                if (node == null) return new Node(key);
                if (key < node.key) node.left = insert(node.left, key);
                else if (key > node.key) node.right = insert(node.right, key);
                return node;
            }
            static boolean contains(Node node, int key) {
                if (node == null) return false;
                if (node.key == key) return true;
                return key < node.key ? contains(node.left, key) : contains(node.right, key);
            }
            public static void main(String[] args) {
                Node root = null;
                for (int key : new int[]{7, 3, 12, 1, 9}) root = insert(root, key);
                System.out.println(contains(root, 9));
            }
        }
    """),
    "avl": source("""
        class Main {
            static class Node { int key, height=1; Node left,right; Node(int key){this.key=key;} }
            static int height(Node n){return n==null?0:n.height;}
            static void refresh(Node n){n.height=1+Math.max(height(n.left),height(n.right));}
            static Node right(Node y){Node x=y.left; y.left=x.right; x.right=y; refresh(y); refresh(x); return x;}
            static Node left(Node x){Node y=x.right; x.right=y.left; y.left=x; refresh(x); refresh(y); return y;}
            static Node insert(Node n,int key){
                if(n==null)return new Node(key);
                if(key<n.key)n.left=insert(n.left,key); else n.right=insert(n.right,key);
                refresh(n); int b=height(n.left)-height(n.right);
                if(b>1 && key<n.left.key)return right(n);
                if(b<-1 && key>n.right.key)return left(n);
                if(b>1){n.left=left(n.left);return right(n);}
                if(b<-1){n.right=right(n.right);return left(n);}
                return n;
            }
            public static void main(String[] args){
                Node root=null; for(int key:new int[]{10,20,30})root=insert(root,key);
                System.out.println("root="+root.key+" height="+root.height);
            }
        }
    """),
    "heap": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                PriorityQueue<Integer> heap = new PriorityQueue<>();
                heap.addAll(List.of(12, 3, 18, 7));
                while (!heap.isEmpty()) System.out.print(heap.remove() + " ");
                System.out.println();
            }
        }
    """),
    "trie": source("""
        import java.util.*;
        class Main {
            static class Node { Map<Character,Node> next=new HashMap<>(); boolean terminal; }
            static void insert(Node root,String word){
                for(char c:word.toCharArray())root=root.next.computeIfAbsent(c,k->new Node());
                root.terminal=true;
            }
            static boolean contains(Node root,String word){
                for(char c:word.toCharArray()){root=root.next.get(c);if(root==null)return false;}
                return root.terminal;
            }
            public static void main(String[] args){Node root=new Node();insert(root,"car");insert(root,"cart");
                System.out.println(contains(root,"car"));}
        }
    """),
    "graph_list": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                List<List<Integer>> graph = new ArrayList<>();
                for(int i=0;i<5;i++)graph.add(new ArrayList<>());
                graph.get(0).add(1); graph.get(1).add(0);
                graph.get(1).add(2); graph.get(2).add(1);
                for(int i=0;i<graph.size();i++)System.out.println(i+": "+graph.get(i));
            }
        }
    """),
    "graph_matrix": source("""
        class Main {
            public static void main(String[] args) {
                int[][] matrix = new int[4][4];
                matrix[0][1] = matrix[1][0] = 1;
                System.out.println("edge 0-1? " + matrix[0][1]);
            }
        }
    """),
    "bfs": source("""
        import java.util.*;
        class Main {
            public static void main(String[] args) {
                List<List<Integer>> graph=List.of(List.of(1,3),List.of(0,2),List.of(1),List.of(0,4),List.of(3));
                boolean[] seen=new boolean[graph.size()]; Queue<Integer> work=new ArrayDeque<>();
                seen[0]=true;work.add(0);
                while(!work.isEmpty()){int v=work.remove();System.out.print(v+" ");
                    for(int n:graph.get(v))if(!seen[n]){seen[n]=true;work.add(n);}}
                System.out.println();
            }
        }
    """),
    "dfs": source("""
        import java.util.*;
        class Main {
            static void visit(List<List<Integer>> graph,int v,boolean[] seen){
                seen[v]=true;System.out.print(v+" ");
                for(int n:graph.get(v))if(!seen[n])visit(graph,n,seen);
            }
            public static void main(String[] args){
                List<List<Integer>> graph=List.of(List.of(1,3),List.of(0,2),List.of(1),List.of(0,4),List.of(3));
                visit(graph,0,new boolean[graph.size()]);System.out.println();
            }
        }
    """),
    "segment_tree": source("""
        class Main {
            static void build(int[] tree,int[] a,int node,int left,int right){
                if(left==right){tree[node]=a[left];return;}
                int mid=(left+right)/2;build(tree,a,node*2,left,mid);build(tree,a,node*2+1,mid+1,right);
                tree[node]=tree[node*2]+tree[node*2+1];
            }
            public static void main(String[] args){
                int[] values={3,7,12,18};int[] tree=new int[values.length*4];
                build(tree,values,1,0,values.length-1);System.out.println("total="+tree[1]);
            }
        }
    """),
    "fenwick_tree": source("""
        class Main {
            static class Fenwick {
                int[] bit; Fenwick(int n){bit=new int[n+1];}
                void add(int i,int delta){for(++i;i<bit.length;i+=i&-i)bit[i]+=delta;}
                int prefix(int i){int total=0;for(++i;i>0;i-=i&-i)total+=bit[i];return total;}
            }
            public static void main(String[] args){Fenwick f=new Fenwick(5);
                for(int i=0;i<5;i++)f.add(i,i+1);System.out.println(f.prefix(3));}
        }
    """),
    "union_find": source("""
        class Main {
            static class DisjointSet {
                int[] parent;
                DisjointSet(int n){parent=new int[n];for(int i=0;i<n;i++)parent[i]=i;}
                int find(int x){return parent[x]==x?x:(parent[x]=find(parent[x]));}
                void unite(int a,int b){a=find(a);b=find(b);if(a!=b)parent[b]=a;}
            }
            public static void main(String[] args){DisjointSet set=new DisjointSet(6);
                set.unite(0,1);set.unite(1,4);System.out.println(set.find(0)==set.find(4));}
        }
    """),
    "bloom_filter": source("""
        import java.util.*;
        class Main {
            static class Bloom {
                BitSet bits=new BitSet(64);
                int h1(String s){return Math.floorMod(s.hashCode(),64);}
                int h2(String s){int h=0;for(char c:s.toCharArray())h=h*131+c;return Math.floorMod(h,64);}
                void add(String s){bits.set(h1(s));bits.set(h2(s));}
                boolean maybeContains(String s){return bits.get(h1(s))&&bits.get(h2(s));}
            }
            public static void main(String[] args){Bloom filter=new Bloom();filter.add("approved");
                System.out.println(filter.maybeContains("approved"));}
        }
    """),
    "skip_list": source("""
        import java.util.*;
        class Main {
            static class Node {int key;Node[] next;Node(int key,int level){this.key=key;next=new Node[level];}}
            static class SkipList {
                Node head=new Node(Integer.MIN_VALUE,4);Random random=new Random(1);
                void add(int key){int level=1+random.nextInt(4);Node node=new Node(key,level),current=head;
                    for(int i=level-1;i>=0;i--){while(current.next[i]!=null&&current.next[i].key<key)current=current.next[i];
                        node.next[i]=current.next[i];current.next[i]=node;}}
                boolean contains(int key){Node current=head;for(int i=3;i>=0;i--)
                    while(current.next[i]!=null&&current.next[i].key<key)current=current.next[i];
                    return current.next[0]!=null&&current.next[0].key==key;}
            }
            public static void main(String[] args){SkipList list=new SkipList();list.add(3);list.add(12);list.add(7);
                System.out.println(list.contains(7));}
        }
    """),
}


def java_program(structure_id: str) -> str:
    try:
        return JAVA_PROGRAMS[structure_id]
    except KeyError as exc:
        raise ValueError(f"No Java complete program for {structure_id!r}") from exc
