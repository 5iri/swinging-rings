// Sixteen slots. Store phase and speed in steps of 1/256 turn.
// The speed saturates, so repeated corrections cannot wrap it the wrong way.
module tracker
  (input logic clk, first, valid, input logic [3:0] sample, output logic [3:0] prediction);
  logic [7:0] phase;
  logic signed [4:0] speed;
  assign prediction = phase[7:4];
  wire signed [3:0] error = sample - prediction;
  wire up = valid && error > 0;
  wire down = valid && error < 0;
  wire signed [1:0] vote = down ? -2'sd1 : {1'b0, up};
  wire limit = (up && speed == 15) || (down && speed == -16);

  always_ff @(posedge clk) begin
    if (first) begin
      phase <= {sample, 4'd8};
      speed <= 0;
    end else begin
      phase <= phase + 8'(speed) + (8'(vote) << 3);
      if (!limit) speed <= speed + 5'(vote);
    end
  end
endmodule
