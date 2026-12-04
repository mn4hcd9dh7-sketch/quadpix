%% Unit test of the fixed Huffman ROM tables (rom_*.hex) used by the encoder and decoder RTL
% For each of the 4 ROMs (predictor off/on x value/length table), checks:
%   1  256 entries, the hex files equal tables.mat
%   2  every symbol has a code of 1..15 bits (MAX_CODE_W) and the code fits in its length
%   3  canonical: codes = canonical_codes(lengths), the order the decoder assumes
%   4  prefix-free: no code word is the start of another (checked on 15-bit intervals)
%   5  complete: Kraft sum = 1, so every 15-bit pattern starts with a valid code word
%      (consequence: DEC_BAD_CODE can never fire with these tables; only truncation is detectable)
%   6  every code word, alone, decodes back to its own symbol
%   7  round trip of 20000 random symbols through bit packing and the decoder tables
% Then decoder error handling: bad magic / version / mode, truncated payload, all 7 detected.
clear; clc;
here = fileparts(mfilename('fullpath'));
acc = fullfile(here, '..', 'accel'); addpath(acc, fullfile(here, '..', 'codecs'));
S = load(fullfile(acc, 'tables.mat')); T = S.T;
names = {'nopred', 'dpcm'}; nFail = 0;
check = @(ok, msg) fprintf('  [%s] %s\n', ternary(ok, 'pass', 'FAIL'), msg);
rng(11093);
for m = 1:2
    for tb = 'VC'
        L = T.mode(m).([tb 'len'])(:); C = T.mode(m).([tb 'code'])(:);
        fn = sprintf('rom_%s_%s.hex', names{m}, tb);
        fprintf('%s\n', fn);
        txt = strsplit(strtrim(fileread(fullfile(acc, fn))));
        fl = cellfun(@(s) hex2dec(s(1:2)), txt).'; fc = cellfun(@(s) hex2dec(s(3:6)), txt).';
        ok = [numel(txt) == 256 && isequal(fl, L) && isequal(fc, C), ...
              all(L >= 1 & L <= 15) && all(C < 2.^L), ...
              isequal(canonical_codes(L), C)];
        lo = C .* 2.^(15 - L); hi = lo + 2.^(15 - L);           % 15-bit interval of each code word
        [lo2, o] = sort(lo); hi2 = hi(o);
        ok(4) = all(lo2(2:end) >= hi2(1:end-1));
        ok(5) = abs(sum(2.^-L) - 1) < 1e-12;
        [fcd, cnt, fi, sl] = canon_tables(L);
        dec1 = arrayfun(@(s) decode_one(dec2bin(C(s), L(s)) - '0', fcd, cnt, fi, sl), (1:256).');
        ok(6) = isequal(dec1, (0:255).');
        sym = randi([0 255], 20000, 1);
        bits = cell2mat(arrayfun(@(s) dec2bin(C(s + 1), L(s + 1)) - '0', sym, 'UniformOutput', false).');
        out = zeros(size(sym)); pos = 1;
        for i = 1:numel(sym), [out(i), pos] = decode_one(bits, fcd, cnt, fi, sl, pos); end
        ok(7) = isequal(out, sym) && pos == numel(bits) + 1;
        msgs = {'256 entries, file = tables.mat', sprintf('lengths %d..%d bits, codes fit', min(L), max(L)), ...
                'canonical order', 'prefix-free', sprintf('complete (Kraft sum %.6f)', sum(2.^-L)), ...
                'each code word decodes to its symbol', sprintf('20000-symbol round trip (%d bits)', numel(bits))};
        for k = 1:7, check(ok(k), msgs{k}); end
        nFail = nFail + sum(~ok);
    end
end

fprintf('decoder error detection\n');
img = uint8(randi([0 255], 9, 17));
good = quadpix_encode(img, 1, 1, T);
cases = {'QP:BAD_MAGIC', @(b) setb(b, 1, 'R'); 'QP:BAD_VERSION', @(b) setb(b, 3, 1); ...
         'QP:BAD_MODE', @(b) setb(b, 8, 8); 'QP:BAD_MODE', @(b) setb(b, 4, 0, 5, 0); ...
         'QP:TRUNCATED', @(b) b(1:5); 'QP:TRUNCATED', @(b) b(1:end-3); ...
         'QP:TRUNCATED', @(b) [setb(b(1:8), 8, 3), b(9:20)]};
for k = 1:size(cases, 1)
    try, quadpix_decode(cases{k, 2}(good), T); id = 'none'; catch e, id = e.identifier; end
    ok = strcmp(id, cases{k, 1}); nFail = nFail + ~ok;
    check(ok, sprintf('case %d: expected %s, got %s', k, cases{k, 1}, id));
end
fprintf('\n%s: %d failures\n', ternary(nFail == 0, 'ALL PASSED', 'FAILED'), nFail);

function b = setb(b, varargin), for i = 1:2:numel(varargin), b(varargin{i}) = varargin{i + 1}; end, end
function s = ternary(c, a, b), if c, s = a; else, s = b; end, end
function [sym, pos] = decode_one(bits, fc, cnt, fi, sl, pos)
    if nargin < 6, pos = 1; end
    c = 0;
    for l = 1:numel(fc)
        c = 2 * c + bits(pos); pos = pos + 1; d = c - fc(l);
        if d >= 0 && d < cnt(l), sym = sl(fi(l) + d); return; end
    end
    sym = -1;
end
function [firstcode, count, firstidx, symlist] = canon_tables(L)
    maxL = max(L); used = find(L > 0);
    [~, o] = sortrows([L(used), used]); symlist = used(o) - 1;
    count = accumarray(L(used), 1, [maxL 1]); firstcode = zeros(maxL, 1); firstidx = zeros(maxL, 1);
    c = 0; idx = 1;
    for l = 1:maxL, firstcode(l) = c; firstidx(l) = idx; c = (c + count(l)) * 2; idx = idx + count(l); end
end
