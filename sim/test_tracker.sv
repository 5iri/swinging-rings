module test #(parameter int SHIFT = 1, W = 16);
  logic clk = 0, first, valid;
  integer count = 0;
`ifdef EARLY_LATE
  logic [3:0] sample, prediction, wanted;
  tracker dut(.*);
`else
  logic [4:0] sample, prediction, wanted;
`ifdef SLOT
  slot_tracker dut(.*);
`else
  tracker #(.SHIFT(SHIFT), .W(W)) dut(.*);
`endif
`endif
  initial begin
    while ($fscanf('h80000000, "%d %d %d %d", first, valid, sample, wanted) == 4) begin
      #1 clk = 1;
      #1 clk = 0;
      if (prediction !== wanted) $fatal(1, "Mismatch on vector %d", count);
      count = count + 1;
    end
    $display("%0d matched", count);
  end
endmodule
