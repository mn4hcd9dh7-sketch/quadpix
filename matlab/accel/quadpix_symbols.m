function [vals, cnt, rec] = quadpix_symbols(img, pred, step)
%QUADPIX_SYMBOLS  Front half of the encoder: closed-loop predictor + quantizer -> RLE (bit-exact with the RTL).
%   pred : 0 = no predictor (p = 0), 1 = DPCM (p = reconstructed left pixel, 0 at the start of every row)
%   step : 1 (lossless), 3 (max error 1) or 4 (max error 2)
%   vals : run values 0..255 (Huffman table V),  cnt : run lengths 1..256 (Huffman table C codes cnt-1)
%   rec  : the image the decoder will rebuild
%
%   Per pixel (rtl/quadpix_pkg.sv quantize / reconstruct):
%     r = x - p
%     q = sign(r) * mag(|r|),  mag = |r| (step 1),  (|r|*171 + 256) >> 9 (step 3),  (|r| + 1) >> 2 (step 4)
%     x^ = clip(p + q*step, 0, 255)  (step 1: x^ = x),  next p = x^,  symbol = q mod 256
%   Step 4 rounds a tie (|r| = 2) toward zero: rounding it away from zero makes a flat area
%   oscillate +1, -1, +1, ... forever and destroys the runs.
    assert(any(step == [1 3 4]) && any(pred == [0 1]), 'bad mode');
    x = double(img);
    [h, w] = size(x);
    if step == 1
        if pred, s = mod([x(:, 1), diff(x, 1, 2)], 256); else, s = x; end
        rec = img;
    else
        s = zeros(h, w); r8 = zeros(h, w); p = zeros(h, 1);
        for c = 1:w                                    % one column at a time, all rows in parallel
            q = quantize_res(x(:, c) - p, step);
            s(:, c) = mod(q, 256);
            xh = min(max(p + q * step, 0), 255);
            r8(:, c) = xh;
            if pred, p = xh; end
        end
        rec = uint8(r8);
    end
    v    = reshape(s.', 1, []);                          % raster scan, row by row
    last = [find(diff(v) ~= 0), numel(v)];
    lens = diff([0 last]);
    nchk = ceil(lens / 256);
    vals = repelem(v(last), nchk);
    cnt  = repelem(256, sum(nchk));
    cnt(cumsum(nchk)) = lens - 256 * (nchk - 1);         % run lengths 1..256
end

function q = quantize_res(r, step)
    a = abs(r);
    if step == 3, m = floor((a * 171 + 256) / 512); else, m = floor((a + 1) / 4); end
    q = sign(r) .* m;
end
