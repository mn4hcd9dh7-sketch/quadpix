%% Size test for the accelerator codec (quadpix_encode / quadpix_decode), every mode
% Needs accel/tables.mat (created by run_accel_study or accel_train_tables).
clear; clc;
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, '..', 'codecs'), fullfile(here, '..', 'accel'));
S = load(fullfile(here, '..', 'accel', 'tables.mat')); T = S.T;
photo = imread(fullfile(here, '..', '..', 'images', 'natural', 'nat_05.png'));
sizes = [1 1; 1 2; 2 1; 1 1000; 1000 1; 3 5; 7 13; 8 8; 9 17; 31 33; 255 255; 256 256; 513 769; 1081 1921; 2160 3840];
contents = {'random', 'constant', 'gradient', 'photo'};
rng(11093); nRun = 0; nFail = 0;
for s = 1:size(sizes, 1)
    h = sizes(s, 1); w = sizes(s, 2);
    for c = 1:numel(contents)
        switch contents{c}
            case 'random',   img = uint8(randi([0 255], h, w));
            case 'constant', img = uint8(200 * ones(h, w));
            case 'gradient', img = uint8(round(repmat(linspace(0, 255, w), h, 1)));
            case 'photo',    img = imresize(photo, [h w]);
        end
        for pred = 0:1
            for step = [0 1 3 4]                  % 0 = raw
                nRun = nRun + 1;
                try
                    [enc, info] = quadpix_encode(img, pred, step, T);
                    rec = quadpix_decode(enc, T);
                    e = max(abs(double(rec(:)) - double(img(:))));
                    ok = isequal(size(rec), size(img)) && e <= floor(step / 2) && numel(enc) == 8 + ceil(info.nbits / 8);
                catch err
                    ok = false; fprintf('%dx%d %s pred%d step%d: %s\n', h, w, contents{c}, pred, step, err.message);
                end
                if ~ok, nFail = nFail + 1; fprintf('FAIL %dx%d %s pred%d step%d\n', h, w, contents{c}, pred, step); end
            end
        end
    end
    fprintf('%dx%d ok so far (%d failures)\n', h, w, nFail);
end
fprintf('\n%d of %d size/content/mode combinations passed, %d failed.\n', nRun - nFail, nRun, nFail);
