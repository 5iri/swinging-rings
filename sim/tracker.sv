// Phase and speed in units of 1/(2^W) turns. A missing input advances phase only.
// SHIFT=1 corrects half the error. SHIFT=2 corrects a quarter.
module tracker #(parameter int SHIFT = 1, W = 16)
  (input logic clk, first, valid, input logic [4:0] sample, output logic [4:0] prediction);
  localparam int F = W - 5;
  logic [W-1:0] phase, speed;
  wire [W-1:0] observed = {sample, {F{1'b0}}};
  wire signed [W-1:0] e = valid ? observed - phase : '0;

  // Divide a signed error by 2^n, rounding half-way cases to even.
  function automatic logic [W-1:0] corrected(input logic signed [W-1:0] x, input int n);
    logic up;
    up = x[n-1] && (x[n] || (x & ((W'(1) << (n-1)) - W'(1))) != 0);
    corrected = (x >>> n) + $signed({{(W-1){1'b0}}, up});
  endfunction

  wire [W-1:0] next_speed = speed + corrected(e, 2*SHIFT + 1);
  always_ff @(posedge clk) begin
    speed <= first ? 0 : next_speed;
    phase <= first ? observed : phase + corrected(e, SHIFT) + next_speed;
  end
  assign prediction = phase[W-1:F] + {4'b0, phase[F-1] & (phase[F] | (|phase[F-2:0]))};
endmodule
