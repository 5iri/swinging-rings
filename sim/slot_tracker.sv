// Use the visible slot to measure error. A half-slot offset rounds the output.
module slot_tracker
  (input logic clk, first, valid, input logic [4:0] sample, output logic [4:0] prediction);
  logic [9:0] phase;
  logic signed [9:0] speed;
  assign prediction = phase[9:5];
  wire signed [4:0] error = valid ? sample - prediction : 0;
  wire signed [9:0] next_speed = speed + 10'(error);
  always_ff @(posedge clk) begin
    phase <= first ? {sample, 5'd16} : phase + next_speed + (10'(error) << 3);
    speed <= first ? 0 : next_speed;
  end
endmodule
