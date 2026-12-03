%% Size test for the three codecs (RLE, Huffman, JPEG)
% Every size x content combination must:
%   RLE, Huffman : decode to exactly the original (isequal)
%   JPEG         : decode to an image of the same size and class
% Sizes include 1x1, single rows/columns, odd sizes that are not multiples of 8/16, and 4K.
% Run from any folder:  run('<project>/matlab/tests/test_sizes.m')

clear; clc;
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, '..', 'codecs'));
photo = imread(fullfile(here, '..', '..', 'images', 'natural', 'nat_05.png'));

sizes = [1 1; 1 2; 2 1; 1 1000; 1000 1; 3 5; 7 13; 8 8; 9 17; 15 16; 17 23; 31 33; 64 64; 100 37; ...
         255 255; 256 256; 480 640; 513 769; 720 1280; 1080 1920; 1081 1921; 1200 1600; 2160 3840; 3000 4000];
contents = {'random', 'constant', 'two-level', 'gradient', 'photo'};

rng(11093);
nFail = 0; nRun = 0;
fprintf('%-11s %-10s | %-5s %-5s %-5s | %8s %8s %8s | %s\n', 'size', 'content', 'RLE', 'Huff', 'JPEG', 'CR RLE', 'CR Huff', 'CR JPEG', 'note');
for s = 1:size(sizes, 1)
    h = sizes(s, 1); w = sizes(s, 2);
    for c = 1:numel(contents)
        switch contents{c}
            case 'random',    img = uint8(randi([0 255], h, w));
            case 'constant',  img = uint8(77 * ones(h, w));                 % one symbol only, runs >> 255
            case 'two-level', img = uint8(255 * (rand(h, w) > 0.5));
            case 'gradient',  img = uint8(round(repmat(linspace(0, 255, w), h, 1)));
            case 'photo',     img = imresize(photo, [h w]);                 % real content at this size
        end
        nRun = nRun + 1; note = '';
        okR = false; okH = false; okJ = false; crR = NaN; crH = NaN; crJ = NaN;
        try
            r = rle_encode(img);
            okR = isequal(rle_decode(r, size(img)), img);
            crR = numel(img) / (2 * numel(r.vals));
        catch e, note = [note 'RLE: ' e.message ' ']; end
        try
            hc = huff_encode(img);
            okH = isequal(huff_decode(hc), img);
            crH = numel(img) / (numel(hc.bytes) + 256);
        catch e, note = [note 'Huffman: ' e.message ' ']; end
        try
            t = [tempname '.jpg'];
            imwrite(img, t, 'jpg', 'Quality', 75);
            rec = imread(t); crJ = numel(img) / dir(t).bytes; delete(t);
            okJ = isequal(size(rec), size(img)) && isa(rec, 'uint8');
        catch e, note = [note 'JPEG: ' e.message ' ']; end
        ok = okR && okH && okJ;
        nFail = nFail + ~ok;
        if ~ok || c == 1 || c == 5     % print every failure, and two rows per size to keep the log short
            fprintf('%-11s %-10s | %-5s %-5s %-5s | %8.2f %8.2f %8.2f | %s\n', sprintf('%dx%d', h, w), contents{c}, ...
                tf(okR), tf(okH), tf(okJ), crR, crH, crJ, note);
        end
    end
end
fprintf('\n%d of %d size/content combinations passed, %d failed.\n', nRun - nFail, nRun, nFail);

function s = tf(b)
    if b, s = 'ok'; else, s = 'FAIL'; end
end
