function L = huff_code_lengths(freq)
% Code length of every symbol of a (static) Huffman code; 0 for unused symbols.
    freq = double(freq(:));
    sym  = find(freq > 0);
    n    = numel(sym);
    L    = zeros(size(freq));
    if n == 1, L(sym) = 1; return; end
    w      = [freq(sym); zeros(n - 1, 1)];           % node weights (leaves first)
    parent = zeros(2*n - 1, 1);
    alive  = [true(n, 1); false(n - 1, 1)];
    for t = 1:n-1
        idx = find(alive);
        [~, o] = sort(w(idx));
        a = idx(o(1)); b = idx(o(2));
        node = n + t;
        w(node) = w(a) + w(b);
        parent([a b]) = node;
        alive([a b]) = false; alive(node) = true;
    end
    depth = zeros(2*n - 1, 1);
    for k = 2*n - 2:-1:1
        depth(k) = depth(parent(k)) + 1;
    end
    L(sym) = depth(1:n);
end
