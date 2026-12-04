%% Export golden-model test vectors for the SystemVerilog testbench -> ../../rtl/tb/vectors/
% Per case <name>: <name>_pix.hex   input pixels, raster order, one byte per line ($readmemh)
%                  <name>_enc.hex   expected out_enc stream (header + payload), one byte per line
%                  <name>_dec.hex   expected out_dec pixels (= input for lossless/raw)
% index.txt: one line per case: name W H step pred stream_bytes runs   (step 0 = raw)
clear;
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, '..', 'accel'), fullfile(here, '..', 'codecs'));
S = load(fullfile(here, '..', 'accel', 'tables.mat')); T = S.T;
out = fullfile(here, '..', '..', 'rtl', 'tb', 'vectors'); if ~exist(out, 'dir'), mkdir(out); end
photo = imread(fullfile(here, '..', '..', 'images', 'natural', 'nat_05.png'));
rng(11093);
imgs = {'ex6x2',     uint8([100 100 100 102 102 102; 50 50 50 50 51 51]);
        'one1x1',    uint8(77);
        'const33x5', uint8(200 * ones(5, 33));
        'rand7x13',  uint8(randi([0 255], 13, 7));
        'grad64x8',  uint8(round(repmat(linspace(0, 255, 64), 8, 1)));
        'edges16x16',uint8(255 * (mod((1:16)' + (1:16), 4) < 2));
        'photo48x32',photo(101:132, 201:248);
        'longrun600x2', uint8([zeros(1, 600); 255 * ones(1, 600)])};
fid = fopen(fullfile(out, 'index.txt'), 'w');
fprintf(fid, '# name W H step pred stream_bytes runs   (step 0 = raw; golden model quadpix_encode v2)\n');
n = 0;
for i = 1:size(imgs, 1)
    img = imgs{i, 2}; [h, w] = size(img);
    for step = [1 3 4 0]
        for pred = 0:1
            if step == 0 && pred == 1, continue; end
            [b, info] = quadpix_encode(img, pred, step, T);
            rec = quadpix_decode(b, T);
            name = sprintf('%s_s%d_p%d', imgs{i, 1}, step, pred);
            wr(fullfile(out, [name '_pix.hex']), reshape(img.', 1, []));
            wr(fullfile(out, [name '_enc.hex']), b);
            wr(fullfile(out, [name '_dec.hex']), reshape(rec.', 1, []));
            fprintf(fid, '%s %d %d %d %d %d %d\n', name, w, h, step, pred, numel(b), info.runs);
            n = n + 1;
        end
    end
end
fclose(fid);
fprintf('exported %d cases to %s\n', n, out);
function wr(fn, v), f = fopen(fn, 'w'); fprintf(f, '%02X\n', v); fclose(f); end
