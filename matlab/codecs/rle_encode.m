function r = rle_encode(img)
% Byte-wise RLE of the raster scan (row by row). Runs longer than 255 are split.
    x    = reshape(img.', 1, []);
    last = [find(diff(double(x)) ~= 0), numel(x)];   % index of the last pixel of each run
    lens = diff([0 last]);
    nchk = ceil(lens / 255);                         % chunks per run
    r.vals = repelem(x(last), nchk);
    cnts = repelem(255, sum(nchk));
    cnts(cumsum(nchk)) = lens - 255 * (nchk - 1);    % last chunk holds the remainder
    r.cnts = uint8(cnts);
end
