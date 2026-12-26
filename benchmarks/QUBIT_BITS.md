# How many bits can be read back from one qubit

## Protocol

This section was committed before any proof was attempted. A local search had already reproduced the published values for 4 to 8 bits.

**Question.** $n$ bits are encoded in one qubit. The receiver chooses one bit and measures. Sender and receiver may share
random numbers. What is the largest probability $p_n$ of reading the chosen bit correctly? By
[Ambainis, Leung, Mancinska and Ozols](https://arxiv.org/abs/0810.2937),

$$p_n=\frac12+\frac1{2n}\max_{v_i\in S^2}\;\mathop{\mathrm{mean}}_{s\in\{\pm1\}^n}\Big\|\sum_i s_iv_i\Big\|.$$

**Baseline.** The same paper proves $p_n\le\frac12+\frac1{2\sqrt n}$, which is reached for $n=2,3$. For $n=4$ this gives 0.75, and the best known
code gives $\frac12+\frac{1+\sqrt3}{8\sqrt2}=0.741481\ldots$. The authors write that they do not know whether it is optimal. For $n=5$ the best known value is
$\frac12+\frac1{20}\sqrt{2(5+\sqrt{17})}=0.713578\ldots$.

**Success.** A complete proof of the maximum for $n=4$: every configuration is covered, all inequalities are checked in exact
or outward-rounded arithmetic, and a second program with a different arithmetic confirms it.

**Extra.** The same for $n=5$. **Failure.** Any region of $n=4$ left undecided.

**Prediction.** The known code is optimal for $n=4$. The proof is feasible for $n=4$ and doubtful for $n=5$.

**Null hypothesis.** The known codes are already optimal, so a proof gives certainty and not a better code.
