# MNIST-1D

This is the [original data file](https://github.com/greydanus/mnist1d/blob/master/mnist1d_data.pkl) from [Samuel James Greydanus and Dmitry Kobak’s MNIST-1D project](https://proceedings.mlr.press/v235/greydanus24a.html). Each synthetic digit is a sequence of 40 numbers. The [upstream license](LICENSE) is included.

Git blob `1bfc1d6ad5b58afbc88a94008c772278b6c29e32`. The [loader](../learn.py) checks the bytes before reading four arrays. It never runs the pickle.

Use 3,200 of the 4,000 development signals for fitting. The remaining 800 choose the training settings. Keep the 1,000 published test signals separate.
