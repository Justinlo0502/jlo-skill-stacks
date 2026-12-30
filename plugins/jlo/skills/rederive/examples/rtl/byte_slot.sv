// One byte of storage. A sender holds its offer until accepted.
module byte_slot (
    input  logic       clk,
    input  logic       reset,
    input  logic       in_valid,
    output logic       in_ready,
    input  logic [7:0] in_data,
    output logic       out_valid,
    input  logic       out_ready,
    output logic [7:0] out_data
);
    logic full;

    assign in_ready  = !reset && (!full || out_ready);
    assign out_valid = !reset && full;

    always_ff @(posedge clk) begin
        if (reset) begin
            full <= 1'b0;
        end else if (in_ready) begin
            full <= in_valid;
            if (in_valid)
                out_data <= in_data;
        end
    end
endmodule
