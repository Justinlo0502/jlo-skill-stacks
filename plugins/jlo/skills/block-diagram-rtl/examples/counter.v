module counter (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       load,
    input  wire       en,
    input  wire [7:0] d,
    output wire [7:0] count,
    output wire       tc
);
    reg [7:0] count_q;

    wire [7:0] count_d = load ? d : count_q + 8'd1;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n)
            count_q <= 8'd0;
        else if (load || en)
            count_q <= count_d;
    end

    assign count = count_q;
    assign tc = (count_q == 8'd255);
endmodule
