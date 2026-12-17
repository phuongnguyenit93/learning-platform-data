# Kiểm tra hàng đang chuyển giữa hai company code khi bên nhận ghi nhận sau ngày chốt của bên gửi

## 1. Mục tiêu và kết quả cần đạt

Khi bên giao đã ghi nhận phải thu nội bộ nhưng bên nhận chưa nhập hàng và chưa ghi phải trả, chênh lệch giữa hai sổ có thể xuất phát từ thời điểm ghi nhận. Không thể xử lý chỉ bằng cách đưa hai báo cáo về cùng ngày chạy hoặc ép trạng thái đối chiếu thành “Matched”. Cần xác định giao dịch thuộc kỳ nào, ai kiểm soát hàng tại ngày chốt và chứng từ nào đã thực sự được hạch toán.

Bài này sử dụng riêng nhánh IC-08 của tình huống TM-08. Mục tiêu là kiểm tra một chuyến mua bán nội bộ giữa hai company code tại ranh giới tháng 06 và tháng 07/2026, bổ sung phần ghi nhận còn thiếu theo quyết định đã cho và ngăn việc ghi trùng khi bên nhận hoàn tất quy trình thông thường.

Sau khi học, bạn có thể:

1. Phân biệt ngày xuất thực tế, ngày chuyển quyền kiểm soát, ngày nhận hàng, posting date và thời điểm hệ thống nhận dữ liệu.
2. Đọc đúng company code, đối tác nội bộ, material và tham chiếu chung của hai bên.
3. Xác định lượng và giá trị hàng đang chuyển tại 23:59 ngày 30/06/2026.
4. Đối chiếu phải thu của TM01 với phải trả của TM02 trên cùng phạm vi kỳ và tiền tệ.
5. Nhận biết phần đã được quy trình SAP tự ghi nhận trước khi đề xuất bút toán bổ sung.
6. Lập bộ điều chỉnh cuối kỳ ở TM02 có phê duyệt và đủ liên kết.
7. Xử lý ngày 01/07 bằng phương án phù hợp với quy trình nhận/ghi hóa đơn, giữ đúng một nghĩa vụ 2.000.000.
8. Phân biệt GR/IR với phải trả, hàng đang chuyển kế toán với lượng khả dụng trong kho, đối chiếu nội bộ với loại trừ hợp nhất.
9. Kiểm thử retry, hoàn nhập, khóa kỳ và quyền phê duyệt mà không làm sai ngày giao nhận thực tế.

Các bước dưới đây là hướng dẫn thực hành và kết quả kỳ vọng. Chúng không xác nhận đã chạy IC-08 trên một hệ thống SAP cụ thể. Tên ứng dụng, cách ghi điều chỉnh và tài khoản cần được xác nhận theo sản phẩm, release và thiết kế của môi trường thực hành.

## 2. Dữ kiện IC-08 cần dùng

### 2.1. Phạm vi độc lập

IC-08 là giao dịch mua bán giữa hai pháp nhân được quản lý trong hai company code. Vật tư dùng riêng mã **HH-IC**. Không cộng dữ liệu này vào bán hàng KH-08, vật tư HH-08, PO-08 hoặc các số kiểm soát 30 chiếc/3.300.000 của ca thương mại chính.

Bộ dữ kiện đủ để làm bài:

| Nội dung | Dữ kiện |
|---|---|
| Bên giao | TM01 |
| Bên nhận | TM02 |
| Giao dịch chung | IC-08 |
| Vật tư | HH-IC |
| Số lượng | 10 chiếc |
| Giá mua bán nội bộ | 200.000 đồng/chiếc |
| Giá trị giao dịch | 10 × 200.000 = 2.000.000 VND |
| Điều kiện chuyển kiểm soát của bài | Khi bên giao bàn giao cho nhà vận tải ngày 30/06 |
| Ghi nhận bên giao | Phải thu nội bộ 2.000.000 ngày 30/06 |
| Lịch nguồn của bên mua | Ghi hàng và phải trả ngày 01/07 |
| Mốc chốt | 23:59 ngày 30/06/2026, giờ Việt Nam |
| Trạng thái trước điều chỉnh | 10 chiếc đang chuyển; hai sổ chi tiết lệch 2.000.000 |
| Quyết định cuối tháng | Kế toán TM02 phê duyệt bổ sung hàng đang chuyển và phải trả nội bộ, cùng 2.000.000 |
| Khi nhận ngày 01/07 | Chuyển hàng đang đi đường sang tồn tại kho |
| Chống ghi trùng | Nếu quy trình nhận tự ghi khoản phải trả, hoàn nhập phần tạm trước ghi nhận chính thức |
| Kết quả sau nhận | Một khoản phải trả 2.000.000, không phải hai khoản |

TM01 và TM02 là nhãn nghiệp vụ trong tình huống. Trước thực hành, xác nhận chúng ánh xạ tới company code, company/trading partner, BP customer và BP supplier nào. Không suy ra mã kỹ thuật chỉ từ tên nhãn.

### 2.2. Những dữ kiện không được tự thêm

Bài không cho giá vốn của HH-IC tại TM01. Giá bán nội bộ 200.000/chiếc không đủ để tính giá vốn hoặc lợi nhuận nội bộ. Vì vậy, không ghi giảm tồn của bên giao ở mức 2.000.000 chỉ vì phải thu nội bộ bằng 2.000.000.

Bài cũng không yêu cầu thanh toán IC-08, không cung cấp khoản tiền đã chi/thu cho giao dịch này và không đưa ra bài tính thuế riêng cho IC-08. Các bảng dưới dùng giá trị đối chiếu đã cho là 2.000.000, không tự thêm thuế, phí hoặc tỷ giá làm số hai bên thay đổi.

Tài khoản số cụ thể, price control, valuation class, plant nhận và quy trình STO/billing của hệ thống chưa được cung cấp. Phải đọc thực tế trước khi ánh xạ bút toán minh họa vào chức năng SAP.

### 2.3. Bốn mốc của dòng thời gian

| Mốc | TM01 | TM02 | Điều cần chứng minh |
|---|---|---|---|
| Ngày 30/06, bàn giao nhà vận tải | Đã giao theo điều kiện chuyển kiểm soát | Hàng chưa có tại kho nhận | Bằng chứng bàn giao và điều kiện của IC-08 |
| Trước điều chỉnh 30/06 | AR nội bộ 2.000.000 | Lịch nguồn chưa ghi hàng/AP | Chênh lệch đúng 2.000.000 tại cùng mốc |
| Sau điều chỉnh trước khóa kỳ | Giữ AR nội bộ 2.000.000 | Hàng đang chuyển 2.000.000; phải trả nội bộ 2.000.000 | Chênh hai bên bằng 0 |
| Ngày 01/07 sau nhận/ghi chính thức | AR vẫn theo trạng thái thực, chưa có thanh toán trong bài | Tồn tại kho thay hàng đang chuyển; AP chỉ một lần 2.000.000 | Không còn hàng đang chuyển của chuyến đã nhận đủ; không AP kép |

Chưa có giờ bàn giao hoặc giờ nhận cụ thể ngoài ngày đã cho. Khi chạy thật, ghi giờ từ bằng chứng; không tự đặt một timestamp giả để làm báo cáo lọc thuận tiện.

## 3. Tách mốc vật lý, quyền kiểm soát và mốc ghi sổ

### 3.1. Nhận tại kho không phải điều kiện duy nhất trong bài

IC-08 quy định quyền kiểm soát chuyển khi bàn giao cho nhà vận tải ngày 30/06. Bên nhận không thể bỏ qua giao dịch khỏi tháng 06 chỉ vì xe đến hoặc nguồn nhận ghi dữ liệu ngày 01/07.

Đây là điều kiện đã cho của tình huống. Với giao dịch thực khác, phải đọc hợp đồng và bằng chứng được chủ kế toán/chủ nghiệp vụ chấp thuận. Không áp quy tắc “giao cho nhà vận tải luôn là chuyển kiểm soát” cho mọi hợp đồng hoặc chỉ dựa vào một nhãn Incoterm chưa kiểm tra.

Hướng xử lý của bài là bổ sung đúng kỳ ở TM02, không thay đổi ngày nhận thực tế thành 30/06. Được ghi nhận tài sản đang chuyển không có nghĩa hàng đã sẵn sàng để picking hoặc xuất bán tại kho nhận.

### 3.2. Các loại ngày và thời gian

| Trường/mốc | Dùng để trả lời câu hỏi nào? | Rủi ro nếu dùng nhầm |
|---|---|---|
| Ngày giờ bàn giao thực tế | Hàng đã rời nguồn/bàn giao cho nhà vận tải chưa? | Dùng ngày lập phiếu thay sự kiện thực |
| Ngày chuyển kiểm soát | Theo điều kiện IC-08, bên nào kiểm soát hàng ở ngày chốt? | Cho rằng chỉ khi GR mới thuộc bên nhận |
| Ngày nhận vật lý | Hàng đến và được nhận ngày nào? | Nhập lùi để làm hai sổ khớp |
| Document date | Ngày chứng từ theo ý nghĩa của ứng dụng | Đồng nhất với posting date hoặc actual event |
| Posting date | Giao dịch vào kỳ kế toán nào? | Báo cáo tháng 06 bỏ sót hoặc ghi trùng |
| Entry/creation timestamp | Khi nào hệ thống tạo/nhận bản ghi? | Lấy thời gian tích hợp làm thời gian giao |
| Cutoff của báo cáo | Tập dữ liệu đang xem gồm những post nào? | So dữ liệu chốt với dữ liệu đã cập nhật về sau |
| Múi giờ | Timestamp thuộc giờ hệ thống hay giờ nghiệp vụ nào? | Đẩy giao dịch qua ranh giới ngày do đổi giờ sai |

Ca IC-08 dùng giờ Việt Nam và chốt 23:59 ngày 30/06. Nếu dữ liệu kỹ thuật lưu UTC, ghi cả cách chuyển đổi và mốc tương ứng. Không tùy chọn múi giờ để một chứng từ nằm trong hoặc ngoài kỳ mong muốn.

### 3.3. Chênh lệch thời điểm và lỗi dữ liệu khác

Một khoản lệch 2.000.000 không tự là timing difference. Phải kiểm tra cùng giao dịch, đối tác, số lượng và giá trị trước khi phân loại.

| Khả năng | Bằng chứng phân biệt |
|---|---|
| Bên nhận chưa ghi đúng kỳ | Nguồn dự kiến/đã ghi 01/07 cùng IC-08, đúng 10 chiếc/2.000.000 |
| Sai đối tác nội bộ | Dòng đã có nhưng thuộc partner khác hoặc partner trống |
| Sai amount/currency | Giá trị, tiền tệ hoặc lượng không khớp |
| Trùng invoice/adjustment | Nhiều khoản cùng nghĩa vụ, cùng nguồn |
| Thiếu goods movement | Chưa có chứng từ vật tư hoặc post bị lỗi |
| Thiếu invoice receipt | GR đã có nhưng chưa có vendor payable theo quy trình |
| Sai report/filter | Kỳ, ledger, amount type hoặc timestamp đọc khác nhau |
| Giao dịch không phải IC-08 | Chỉ tình cờ bằng 2.000.000 hoặc cùng material |
| Chuyển kiểm soát chưa xảy ra | Bằng chứng hợp đồng/sự kiện không đáp ứng mốc đã được chấp nhận |

Trong ca chính, điều kiện chuyển kiểm soát và điều chỉnh TM02 đã được cho rõ. Nhiệm vụ là xác minh dữ liệu và thực hiện thiết kế ghi nhận phù hợp, không viết lại điều kiện để khỏi điều chỉnh.

## 4. Chuẩn bị dữ liệu hai bên và bằng chứng

### 4.1. Bảng ánh xạ giao dịch

| Nhãn bài | Dữ liệu thật cần ghi |
|---|---|
| TM01 | Company code bên giao; company/trading partner; customer nội bộ tương ứng |
| TM02 | Company code bên nhận; company/trading partner; supplier nội bộ tương ứng |
| HH-IC | Material/product và đơn vị cơ sở tại hai plant |
| IC-08 | Reference chung; PO/STO, sales order nếu có, delivery/billing/invoice |
| Xuất ngày 30/06 | Material document/GI, delivery và biên bản bàn giao |
| AR bên giao | Accounting document/năm/item, BP customer, amount/currency |
| Ghi nhận bên mua 01/07 | GR, invoice, accounting documents hoặc lịch nguồn chưa post |
| Điều chỉnh 30/06 | Journal/adjustment document thật, approval và planned reversal nếu có |
| Chuyển sang kho 01/07 | Material/financial document theo phương án được duyệt |
| Đối chiếu | Case/matching reference hoặc bảng kiểm soát có phiên bản |

Không yêu cầu SAP đánh số chứng từ đúng “IC-08”. Nhãn này giúp nối chứng cứ; số thật do hệ thống cấp phải được lưu để truy vết.

### 4.2. Gói chứng cứ bên giao

Thu thập đúng phạm vi được cấp quyền:

1. Điều kiện mua bán và mốc chuyển kiểm soát đã được chấp nhận.
2. PO/STO/sales order hoặc chứng từ thỏa thuận liên quan.
3. Delivery và danh sách material/quantity.
4. GI hoặc chứng từ xuất vật tư liên quan.
5. Bằng chứng bàn giao cho nhà vận tải ngày 30/06.
6. Billing/invoice nội bộ theo quy trình thực tế.
7. Khoản phải thu 2.000.000 và partner TM02.
8. Trạng thái chưa thanh toán/bù trừ hoặc các sự kiện khác nếu có.
9. Dữ liệu report tại cutoff đã chốt.
10. Hủy/đảo/điều chỉnh sau đó nếu phát sinh.

Chỉ nhìn delivery “Completed” chưa chứng minh AR đã ghi. Chỉ có invoice chưa chứng minh hàng đã bàn giao theo điều kiện của bài. Cần nối được chứng từ logistics và tài chính.

### 4.3. Gói chứng cứ bên nhận

- PO/STO và supplying company/plant.
- Inbound delivery hoặc thông báo hàng đang đi nếu có.
- Lịch nguồn ghi hàng và AP ngày 01/07, phân biệt dự kiến với đã post.
- Stock/valuation/transit report trước điều chỉnh.
- Supplier line items và các accrued liabilities liên quan.
- GR/IR nếu quy trình có.
- Adjustment đã có, journal đang nháp và job tự động.
- Mapping partner/reference trên từng bản ghi.
- Quyền post và kỳ 06/2026 có thể xử lý trước khóa.
- Cơ chế reversal/reclassification của ngày 01/07.

Không kết luận TM02 “chưa ghi gì” chỉ vì một report supplier không thấy invoice. Có thể đã có receiving valuated SIT hoặc một khoản accrual ở tài khoản khác cần đưa vào kiểm tra chống trùng.

### 4.4. Phân biệt bằng chứng đọc tài liệu với đã chạy thử

Trong biên bản, tách:

| Trạng thái | Cách ghi phù hợp |
|---|---|
| Đã đọc SAP Help | “Tài liệu mô tả chức năng...” |
| Đã xem cấu hình | “Môi trường này có/không có...” kèm bằng chứng |
| Đã chạy sandbox | Ghi dữ liệu đầu, thao tác, số chứng từ và kết quả |
| Chưa có quyền hoặc dữ liệu | “Chưa kiểm chứng” và điều kiện còn thiếu |
| Kỳ vọng từ tình huống | “Cần đạt...” thay vì “hệ thống đã...” |

Một bài hướng dẫn không phải bằng chứng hệ thống đã tự ghi nhận đúng hàng đang chuyển. Ngược lại, một lần chạy thành công không đủ để tuyên bố mọi quy trình intercompany của SAP có cùng hành vi.

## 5. Nhận diện quy trình SAP đang dùng trước khi điều chỉnh

### 5.1. IC-08 là mua bán nội bộ, không chỉ chuyển vị trí

Bài cho TM01 có phải thu nội bộ và TM02 phải ghi phải trả nội bộ. Vì vậy, không giải quyết ca bằng một direct plant transfer dùng company code clearing rồi xóa phần AR/AP để số hai bên khớp.

Các mô hình SAP có thể khác nhau:

| Mô hình thực tế | Những gì cần tìm | Cách áp dụng với bài |
|---|---|---|
| STO truyền thống có delivery và billing/invoice | GI, delivery, billing, GR, invoice, GR/IR | Phân tích theo chứng từ, kiểm tra phần transit/cutoff chưa ghi |
| Valuated stock in transit | Issuing/receiving SIT và thời điểm transfer of title | Kiểm tra đã có tài sản ở TM02 tại 30/06 chưa |
| Advanced Intercompany Stock Transfer | Value chain, transfer of control, SIT, intercompany invoice | Có thể tự ghi các bước; không thêm adjustment nếu đã đủ |
| Hai hệ thống bán/mua tích hợp | Sales/billing ở bên giao, PO/GR/AP ở bên nhận và interface | Cần reference chung, log và điều chỉnh đúng nơi |
| Direct transfer với company code clearing | Chứng từ transfer và clearing | Không tự thay cho yêu cầu mua bán AR/AP của IC-08 |

Tài liệu SAP về cross-company stock transfer phân biệt biến thể có delivery/billing với các cách chuyển khác. Trong luồng có billing, giá ở bên giao và bên nhận có thể được xác định theo điều kiện, không luôn bằng valuation price của nguồn. Xem [SAP Help — Stock Transfer Procedure for Cross-Company-Code Stock Transfer](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/9993b853dcfcb44ce10000000a174cb4.html).

Không chọn movement type chỉ vì mã đó tạo được lượng ở receiving plant. Trước tiên phải giữ đúng mô hình giao dịch, control transfer và công nợ của bài.

### 5.2. Nếu có valuated stock in transit

SAP có các thủ tục valuated stock in transit giúp theo dõi lượng và giá trị khi hàng đã rời plant nhưng chưa tới đích; có issuing hoặc receiving SIT tùy điểm chuyển quyền trong thiết kế. Xem [SAP Help — Valuated Stock in Transit](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/ee045184edf24e15928397fc12b6296e.html).

Kiểm tra ở mốc 30/06:

1. 10 chiếc nằm ở trạng thái logistics nào.
2. Giá trị đang nằm ở company code nào.
3. Transfer of title/control theo quy trình đã xảy ra chưa.
4. Có receiving valuated SIT tại TM02 chưa.
5. Công nợ supplier có tự sinh từ intercompany invoice chưa.
6. Dòng nào đã có trong sổ nguồn và sổ đối chiếu.
7. Adjustment tạm có đang nháp hoặc đã post ở nơi khác không.

Một stock report có 10 chiếc đang đi không tự chứng minh AP đã ghi. Một G/L có 2.000.000 transit không tự chứng minh lượng material và availability đã được quản lý đúng. Cần xem hai lớp riêng.

### 5.3. Nếu có Advanced Intercompany Stock Transfer

SAP mô tả quy trình advanced với purchase order, delivery, GI, SIT giữa bên giao/bên nhận, billing và supplier invoice. Chuyển kiểm soát được ghi bằng các goods movements tương ứng giữa SIT của hai bên; bước nhận vào kho làm hàng sẵn dùng cho các nghiệp vụ sau. Quy trình này có thể được theo dõi trong Monitor Value Chains. Xem [SAP Help — Advanced Intercompany Stock Transfer](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/136b810e1bf44faa991bd6b7bae14c50.html).

Đó là khả năng sản phẩm, không phải xác nhận môi trường bài đang bật. Chức năng advanced cần setup riêng theo tài liệu. Không thay cấu hình hoặc bật một scope item chỉ để xử lý một khoản cuối kỳ đang có.

Nếu advanced đã ghi đủ tài sản và AP 2.000.000 tại TM02 ngày 30/06, không post thêm tạm 2.000.000. Ca phải kiểm tra cái đã có, so đúng kỳ/partner/reference và ghi kết luận không cần bổ sung. Tình huống IC-08 đặt ra trạng thái ban đầu còn thiếu bên nhận; khi tái tạo ca thử cần giữ đúng trạng thái đó hoặc nêu rõ môi trường đã tự xử lý nên kết quả kiểm thử khác đường thủ công.

### 5.4. Nếu quy trình chưa có ghi nhận tự động phù hợp

Kế toán TM02 đã phê duyệt bổ sung cuối tháng trong dữ kiện. Functional cần cùng kế toán xác định phương án được hỗ trợ:

- Dùng goods movement/SIT đúng quy trình nếu thiết kế hiện tại hỗ trợ và có đủ dữ liệu.
- Dùng adjustment kế toán cuối kỳ có tham chiếu, rồi xử lý hoàn nhập/chuyển loại khi chứng từ chính thức đến.
- Dùng cơ chế accrual hoặc intercompany adjustment đang triển khai, với mapping và reversal được phê duyệt.

Không viết một lệnh chung “post journal vào inventory reconciliation account” cho mọi hệ thống. Tài khoản tồn tự động và tài khoản đối soát nhà cung cấp có những kiểm soát riêng; không post trực tiếp vào tài khoản reconciliation để bỏ sổ chi tiết.

Cần xác nhận đối ứng nghĩa vụ được ghi ở supplier subledger hay một tài khoản phải trả dồn tích nội bộ được kế toán chấp thuận. Dù cách kỹ thuật khác, hồ sơ đối chiếu phải bao gồm nghĩa vụ đúng TM01 và tổng 2.000.000. Không báo “AP supplier đã khớp” nếu thực tế khoản tạm chỉ nằm trên G/L chưa được đưa vào phạm vi đối chiếu đó.

### 5.5. Tài sản kế toán và lượng dùng được trong kho

Nếu adjustment chỉ là journal tài chính:

- Nó có thể ghi giá trị hàng đang đi đường theo thiết kế.
- Nó không tự tạo một material document nhận 10 chiếc.
- Nó không tự tạo HU/bin ở receiving warehouse.
- Nó không làm 10 chiếc trở thành unrestricted/available.
- Nó không tự hoàn tất STO/inbound delivery.

Phải có bảng theo dõi lượng 10 chiếc với reference logistics và giá trị 2.000.000 ở kế toán. Bảng này là reconciliation bridge, không phải bằng chứng quantity đã post trong MM.

Nếu yêu cầu dự án là đồng bộ lượng và giá trị transit ngay trong material subledger, cần thiết kế quy trình hỗ trợ đầy đủ. Không dùng một trường quantity nhập trên journal làm giả quantity của vật tư.

## 6. Tái dựng trạng thái 30/06 trước điều chỉnh

### 6.1. Chốt cùng phạm vi báo cáo

Dùng một bộ tiêu chí thống nhất:

| Tiêu chí | Giá trị ca IC-08 |
|---|---|
| Kỳ | Tháng 06/2026 theo fiscal calendar đã ánh xạ |
| Cutoff nghiệp vụ | 23:59 ngày 30/06/2026, giờ Việt Nam |
| Cặp đối tác | TM01 ↔ TM02 |
| Reference | IC-08 và các chứng từ thật được ánh xạ |
| Material | HH-IC |
| Số lượng | 10 chiếc |
| Transaction currency | VND |
| Giá trị đối chiếu | 2.000.000 |
| Ledger/valuation view | Chọn và ghi cùng cơ sở thực tế |
| Trạng thái nguồn | Trước adjustment được duyệt |
| Mốc trích xuất | Ghi timestamp report và có bao gồm posting mới hay không |

Fiscal period số 06 không nhất thiết là tháng 06 ở mọi fiscal year variant. Xác nhận mapping theo cấu hình; trong bảng bài, “tháng 06” là kỳ lịch của dữ kiện.

Không so AR tháng 06 với AP đã gồm tháng 07 rồi kết luận không có vấn đề cutoff. Số khớp trên báo cáo nhiều tháng không xóa phần thiếu tại kỳ cần khóa.

### 6.2. Đối chiếu quantity

Tại ngày chốt, hàng đã bàn giao theo điều kiện bài nhưng chưa nhận tại kho TM02:

| Chỉ tiêu | Lượng cần giải thích |
|---|---:|
| Giao theo IC-08 | 10 chiếc |
| Nhận tại kho TM02 trước cutoff | 0 chiếc theo lịch nguồn của ca |
| Hàng trên đường của IC-08 | 10 chiếc |
| Hàng sẵn dùng tại kho nhận do IC-08 | 0 chiếc |
| Chênh quantity chưa nhận vật lý | 10 − 0 = 10 chiếc |

“0 tại kho nhận” không đồng nghĩa “TM02 không có tài sản”. Điều kiện chuyển kiểm soát đã được thỏa mãn, nên bài yêu cầu ghi tài sản hàng đang chuyển ở TM02 cuối tháng.

Nếu stock overview đã có transit theo PO/delivery, không cộng thêm 10 từ bảng theo dõi như một lô thứ hai. Hai nguồn có thể cùng mô tả một chuyến; phải nối reference.

### 6.3. Đối chiếu AR/AP theo độ lớn

Để tránh nhầm dấu, bảng học dùng AR và AP đều trình bày theo giá trị dương của nghĩa vụ đối ứng:

| Thời điểm | AR TM01 đối với TM02 | AP/nghĩa vụ nội bộ TM02 đối với TM01 | Chênh đối chiếu |
|---|---:|---:|---:|
| Trước adjustment 30/06 | 2.000.000 | 0 | 2.000.000 |
| Sau adjustment 30/06 | 2.000.000 | 2.000.000 | 0 |

Công thức dùng ở bảng: **chênh = AR bên giao − AP bên nhận, sau khi chuẩn hóa hướng và cùng currency.**

Dữ liệu raw có thể biểu diễn AR Nợ +2.000.000 và AP Có −2.000.000. Khi đó kiểm tra signed sum là +2.000.000 + (−2.000.000) = 0. Không lấy AR − AP raw để ra 4.000.000 rồi gọi đó là lệch thật.

### 6.4. Đối chiếu tài sản ở TM02 trước bổ sung

Theo trạng thái ban đầu của bài, TM02 chưa ghi hàng/AP cho IC-08 trong tháng 06. Cần kiểm tra không có giá trị khác đã ghi sẵn:

- Receiving SIT.
- G/L goods in transit.
- Accrual/intercompany adjustment.
- Invoice đã post nhưng nằm sai partner.
- Chứng từ tháng 06 bị đảo hoặc được post sau thời điểm trích xuất.
- Draft không có tác động số dư.
- Điều chỉnh ở consolidation layer chưa xuất hiện trong source ledger.

Nếu chưa có tài sản và nghĩa vụ tại source ledger, số thiếu là 2.000.000 mỗi bên của bút toán TM02. Nếu chỉ có một phần, không mặc định bổ sung trọn 2.000.000; cần phân tích nguyên nhân và điều chỉnh bộ kỳ vọng theo trạng thái thực, đồng thời báo khác dữ kiện ca tái tạo.

### 6.5. Biên bản nguyên nhân

Mô tả phù hợp:

> IC-08 gồm 10 chiếc HH-IC, tổng 2.000.000 VND. TM01 đã bàn giao cho nhà vận tải và ghi AR ngày 30/06. Theo điều kiện đã duyệt, kiểm soát chuyển tại bàn giao. Lịch nguồn TM02 ghi nhận hàng/AP ngày 01/07, nên sổ tháng 06 trước điều chỉnh thiếu hàng đang chuyển và nghĩa vụ nội bộ 2.000.000. Đây là chênh do thời điểm ghi nhận đã được xác minh, không phải khoản được bù bằng giao dịch khác.

Đính kèm reference và bằng chứng thực. Không ghi chung “timing” cho mọi unmatched item rồi đưa hết vào một journal tổng không có danh sách chuyến.

## 7. Điều chỉnh được duyệt ở TM02 ngày 30/06

### 7.1. Kết quả nghiệp vụ phải đạt

Trước khóa tháng 06, TM02 cần có:

- Tài sản hàng đang chuyển của IC-08: 2.000.000.
- Nghĩa vụ phải trả nội bộ cho TM01: 2.000.000.
- Tham chiếu lượng đang chuyển: 10 chiếc HH-IC.
- Hàng sẵn dùng tại kho nhận: chưa tăng chỉ vì adjustment tài chính.
- Đối chiếu với AR TM01: chênh 0.

Bút toán minh họa theo vai trò tài khoản:

| TM02, ngày 30/06 | Nợ | Có |
|---|---:|---:|
| Hàng đang đi đường/hàng đang chuyển IC-08 | 2.000.000 | |
| Phải trả nội bộ/ghi nhận nghĩa vụ tạm cho TM01 theo thiết kế | | 2.000.000 |
| Tổng | 2.000.000 | 2.000.000 |

Đây là mô hình kinh tế của điều chỉnh, không chỉ định số G/L, transaction hay loại chứng từ áp dụng toàn bộ hệ thống. Phần nghĩa vụ tạm phải được kế toán xác nhận về vị trí sổ chi tiết và phạm vi reconciliation. Không gọi một G/L accrual chưa vào vendor subledger là “invoice supplier đã post”.

### 7.2. Tách nội dung phê duyệt khỏi quyền kỹ thuật

Trong dữ kiện, kế toán TM02 phê duyệt trước khóa. Khi thực hành, hồ sơ cần có:

1. Cặp company code/partner và reference IC-08.
2. Đúng material HH-IC, lượng 10 và giá trị 2.000.000 VND.
3. Bằng chứng chuyển kiểm soát ngày 30/06.
4. AR bên giao và trạng thái thiếu của bên nhận trước bổ sung.
5. Tài khoản/đối tượng ghi nhận hàng đang chuyển và nghĩa vụ.
6. Posting date 30/06, kỳ, ledger, currency và các chiều bắt buộc.
7. Người lập, người kiểm tra, người duyệt và người post.
8. Điều kiện kiểm tra đã có adjustment tự động hay chưa.
9. Phương án ngày 01/07: chuyển loại hoặc hoàn nhập trước ghi chính thức.
10. Tham chiếu hoàn nhập hoặc cơ chế kiểm soát chưa tạo khoản phải trả kép.
11. Owner theo dõi đến khi nhận đủ.
12. Cách xử lý nếu hàng đến trễ, quantity khác hoặc invoice thay đổi.

Có quyền post journal chưa đủ chứng minh đã được duyệt nghiệp vụ. Một attachment approval cũng chưa chứng minh hệ thống chặn đường post ngoài quyết định. Nêu rõ kiểm soát tự động, thủ công và cơ chế giám sát đang dùng.

### 7.3. Kiểm tra chống ghi trùng trước post

Tìm theo IC-08 và các khóa tương ứng ở cả trạng thái posted và pending:

- Journal cuối kỳ đã post.
- Journal còn nháp/đang duyệt.
- Goods movement receiving SIT.
- Supplier invoice tự động.
- Accrual job đã chạy hoặc chuẩn bị chạy.
- Adjustment từ ICMR hoặc consolidation.
- Chứng từ reversal/đảo đã tạo.
- Interface đang retry cùng giao dịch.

Chỉ tìm theo số tiền 2.000.000 là chưa đủ: có thể có nhiều giao dịch cùng amount. Chỉ tìm theo reference text cũng chưa đủ nếu luồng tự động chưa mang đúng text. Kết hợp source document/item, company code, partner, material/quantity, currency và loại nghiệp vụ.

Nếu đã có đúng tài sản/nghĩa vụ cuối tháng, dừng tạo bổ sung và chuyển sang đối chiếu. Nếu mới một mặt được ghi, tìm lý do, không post một bút toán đủ hai mặt làm mặt đã có bị nhân đôi.

### 7.4. Xác định nơi ghi và quyền sử dụng tài khoản

Trước khi lưu, kế toán và Functional thống nhất:

| Vấn đề | Quyết định cần có |
|---|---|
| Adjustment vào source ledger hay reporting layer? | Bài yêu cầu đối chiếu hai sổ chi tiết; phải nêu rõ nơi tác động |
| Hàng đang chuyển thuộc G/L nào? | Tài khoản riêng phù hợp và có reconciliation với quantity/chuyến |
| Nghĩa vụ ở supplier hay accrual G/L? | Cách ánh xạ vào AP/intercompany reconciliation, không bỏ sót |
| Partner nội bộ được nhập ở trường nào? | Company/trading partner theo data model thực |
| Reference để nối reversal/GR/IV | Dùng khóa đủ ổn định, không chỉ free text |
| Có cần special period/ledger khác không? | Theo chính sách, không tự chọn để giấu source mismatch |
| Quyền post và approver | Theo phạm vi company code và giá trị |
| Payment handling | Khoản tạm không tạo lệnh trả kép; dùng cơ chế được duyệt |

Không post thẳng vào reconciliation account của vendor bằng G/L để làm report tổng khớp trong khi vendor subledger vẫn thiếu. Nếu dùng accrued intercompany liability riêng, report đối chiếu phải đưa khoản đó vào đúng tập nghĩa vụ và ghi cầu nối đến invoice về sau.

Không tự tạo material master, plant hay valuation type mới chỉ để có nơi chứa 10 chiếc. Nếu cấu hình thực yêu cầu mở rộng dữ liệu, thực hiện qua quy trình dữ liệu chủ có phê duyệt.

### 7.5. Post và đọc lại

Sau khi đủ điều kiện:

1. Chọn chức năng adjustment/journal hoặc quy trình SIT đã được phê duyệt.
2. Nhập đúng company code TM02 thực, posting date 30/06 và reference.
3. Nhập vai trò tài khoản/partner/currency/amount theo thiết kế.
4. Chạy check/simulate nếu có và xem các dòng phát sinh.
5. Xác nhận tổng Nợ/Có, kỳ, ledger và trạng thái approval.
6. Post bằng người được phân công.
7. Lưu số chứng từ/năm và timestamp.
8. Mở lại chứng từ từ trạng thái posted.
9. Đọc số dư GIT và nghĩa vụ nội bộ.
10. Chạy lại đối chiếu cùng bộ lọc tháng 06.
11. Liên kết kế hoạch nhận/reversal ngày 01/07.

Nếu ứng dụng trả timeout, không post lại ngay. Tra document và log theo reference để xác định commit; amount trùng không thể được xử lý bằng việc bỏ một dòng trên bảng đối chiếu.

### 7.6. Kết quả sau điều chỉnh

| Lớp thông tin tại 23:59 ngày 30/06 | Kết quả IC-08 |
|---|---|
| Vật lý | 10 chiếc trên đường, chưa tại kho TM02 |
| Kiểm soát theo điều kiện bài | Đã chuyển sang bên nhận |
| Tài sản ở TM02 | Hàng đang chuyển 2.000.000 |
| Nghĩa vụ TM02 với TM01 | 2.000.000 |
| AR TM01 với TM02 | 2.000.000 |
| Chênh AR/AP đã chuẩn hóa | 0 |
| Hàng khả dụng tại receiving warehouse | Không tăng từ journal thuần tài chính |
| Thanh toán IC-08 | Không có dữ kiện thanh toán trong bài |

Đối chiếu thành 0 không có nghĩa AR/AP đã được thanh toán hoặc clearing. Hai nghĩa vụ đối ứng còn mở có thể khớp giữa hai công ty mà vẫn chưa trả tiền.

## 8. Ngày 01/07: chuyển sang kho và giữ đúng một khoản phải trả

### 8.1. Chọn phương án theo chứng từ chính thức thực tế

Có hai đường minh họa để hiểu kết quả. Chọn đúng đường đã được kế toán/phụ trách hệ thống phê duyệt; không cộng cả hai.

| Phương án | Khi phù hợp | Điều cần giữ |
|---|---|---|
| Giữ nghĩa vụ đã ghi, chỉ chuyển loại tài sản | Luồng sau đó không ghi thêm AP cho cùng nghĩa vụ và hỗ trợ cách chuyển loại được duyệt | AP vẫn một lần 2.000.000 |
| Hoàn nhập tạm rồi ghi quy trình chính thức | Nguồn nhận/IV sẽ ghi tài sản và AP chính thức | Bút toán tạm được loại đúng một lần trước phần ghi trùng |
| Native SIT chuyển sang unrestricted | Đã quản lý quantity/value theo quy trình SAP hỗ trợ | Không thêm journal làm duplicate tài sản/AP |

Ca nguồn của bài nói ghi hàng và AP ngày 01/07. Vì vậy, nếu chạy đúng nguồn đó có ghi AP mới, phải áp cơ chế hoàn nhập tạm trước ghi nhận chính thức. Phương án chỉ chuyển loại không được dùng đồng thời với một nguồn vẫn tạo thêm AP.

### 8.2. Phương án A: chỉ chuyển loại, nghĩa vụ không ghi lại

Đây là nhánh giải thích độc lập cho hệ thống được thiết kế giữ nghĩa vụ 30/06 và không ghi AP lần nữa.

Ngày 01/07, hàng đến đủ 10 chiếc và điều kiện nhận được xác nhận:

| TM02, chuyển loại tài sản | Nợ | Có |
|---|---:|---:|
| Hàng tại kho/tồn kho theo quy trình phù hợp | 2.000.000 | |
| Hàng đang chuyển IC-08 | | 2.000.000 |

Sau bước này:

- Hàng đang chuyển của IC-08 về 0.
- Hàng tại kho nhận 10 chiếc, giá trị đối chiếu 2.000.000 trong ví dụ.
- AP/nghĩa vụ đã ghi 30/06 vẫn 2.000.000.
- Không phát sinh AP thêm 2.000.000.
- Không có thu/chi tiền.

Bảng là mô hình kinh tế, không cho phép một FI journal tự tạo quantity MM. Nếu hệ thống dùng material movement để đưa 10 chiếc vào kho, phải bảo đảm đối ứng của movement và phần chuyển loại không cộng trùng tài sản. Thiết kế cần nối source document, material subledger và G/L đầy đủ.

### 8.3. Phương án B: hoàn nhập tạm trước quy trình chính thức

Đây là đường cần kiểm soát khi nguồn ghi nhận ngày 01/07 tự tạo lại tài sản và AP.

Bước 1 — Hoàn nhập đúng adjustment tạm, theo chức năng được hỗ trợ:

| TM02, ngày 01/07 | Nợ | Có |
|---|---:|---:|
| Nghĩa vụ/phải trả nội bộ tạm đã ghi 30/06 | 2.000.000 | |
| Hàng đang chuyển tạm IC-08 | | 2.000.000 |

Bước 2 — Ghi quy trình chính thức. Ở mức tổng hợp của bài:

| Ghi nhận chính thức | Nợ | Có |
|---|---:|---:|
| Hàng tại kho TM02 | 2.000.000 | |
| Phải trả nội bộ TM01 | | 2.000.000 |

Hai bảng cho kết quả cuối là tồn tại kho 2.000.000, transit 0 và một AP 2.000.000. Không thực hiện thêm bảng chuyển loại của phương án A.

Chỉ reversal journal tạm do FI tạo thì dùng chức năng reversal tương ứng; chứng từ MM/SD phải được xử lý bằng chức năng của thành phần nguồn. SAP lưu ý reversal FI không đảo đầy đủ mọi giá trị của chứng từ MM. Xem [SAP Help — Reversing Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/a580d1538cdf4608e10000000a174cb4.html).

### 8.4. GR và invoice có thể tách thành hai bước

Không viết rằng mọi GR tự ghi AP. Trong luồng mua hàng định giá thông thường:

1. GR có thể ghi Nợ tồn/Có GR/IR.
2. Invoice receipt ghi Nợ GR/IR/Có vendor payable.
3. Một luồng tự động có thể kết nối các bước, nhưng phải có chứng từ thực để xác nhận.

Với tổng giá trị 2.000.000 và không có chênh trong minh họa:

| Bước chính thức ngày 01/07 | Nợ | Có |
|---|---|---|
| GR | Tồn kho 2.000.000 | GR/IR 2.000.000 |
| IV | GR/IR 2.000.000 | Phải trả nội bộ 2.000.000 |

SAP mô tả GR/IR là tài khoản trung gian giữa hàng nhận và tài khoản nhà cung cấp. Vì vậy, cần tìm invoice/settlement tự sinh trước khi kết luận “bước nhận tự ghi AP”. Xem [SAP Help — Important Accounts for Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/2d70b6531de6b64ce10000000a174cb4.html).

Bảng GR/IV thay cho bảng tổng hợp ghi chính thức, không phải thêm một lần nữa. Nếu đã có Nợ tồn/Có AP 2.000.000 trong mô hình tổng hợp thì không post tiếp hai dòng GR/IV vào cùng bộ dữ liệu.

### 8.5. Kiểm soát thời điểm hoàn nhập

Kế hoạch hoàn nhập phải gắn với sự kiện ghi chính thức và có người theo dõi. Nếu tự động reversal ngày 01/07 nhưng hàng hoặc nguồn invoice bị trễ, cần phát hiện khoảng trống và xử lý theo quyết định kế toán; không coi lịch reversal chạy thành công là đủ đóng giao dịch.

Nếu quy trình chính thức chạy trước reversal, có nguy cơ tạm thời xuất hiện tài sản/AP kép. Theo điều kiện của ca, phải điều phối hoàn nhập trước phần chính thức có tác động trùng. Dùng cơ chế workflow, job dependency hoặc kiểm tra vận hành được hỗ trợ; không dựa vào lời hứa hai người sẽ bấm đúng thứ tự.

Hồ sơ nên ghi:

- Số adjustment gốc.
- Loại reversal hoặc release cần dùng.
- Posting date reversal đã duyệt.
- Điều kiện cho source GR/IV chạy.
- Người chịu trách nhiệm xác nhận kết quả.
- Cách xử lý thất bại/retry ở từng bước.
- Số chứng từ chính thức cuối cùng.
- Kết quả cuối không còn tạm và không bị duplicate.

### 8.6. Bảng kiểm tra chống AP kép

| Trạng thái | AP/nghĩa vụ tạm | AP chính thức | Tổng nghĩa vụ IC-08 | Kết luận |
|---|---:|---:|---:|---|
| Cuối 30/06 sau adjustment | 2.000.000 | 0 | 2.000.000 | Đúng mốc khóa |
| Sau hoàn nhập, trước ghi chính thức | 0 | 0 | 0 tại mốc xử lý trung gian | Cần hoàn tất bước chính thức, chưa đóng ca |
| Sau ghi chính thức 01/07 | 0 | 2.000.000 | 2.000.000 | Đúng sau nhận |
| Quên hoàn nhập | 2.000.000 | 2.000.000 | 4.000.000 | Sai, nghĩa vụ bị nhân đôi |
| Hoàn nhập hai lần ngoài ý muốn | −2.000.000 về phần tạm ròng | 2.000.000 | 0 ròng | Sai dù số có thể bù, cần truy từng chứng từ |
| Giữ nghĩa vụ và chỉ chuyển loại, không AP mới | 2.000.000 theo nghĩa vụ được giữ | 0 ghi mới | 2.000.000 | Đường A, không trộn với B |

Số tổng 2.000.000 chưa đủ nghiệm thu nếu nó được tạo bằng một AP thừa và một khoản Nợ không hợp lệ bù nhau. Phải truy được đúng một nghĩa vụ hợp lệ và lifecycle của phần tạm.

### 8.7. Bảng tài sản cuối cùng

| Mốc | Hàng đang chuyển TM02 | Hàng tại kho từ IC-08 | Tổng tài sản của lô theo giá trị bài |
|---|---:|---:|---:|
| Cuối 30/06 sau bổ sung | 2.000.000 | 0 | 2.000.000 |
| Sau nhận đủ và hoàn tất 01/07 | 0 | 2.000.000 | 2.000.000 |
| Quên loại phần tạm và vẫn ghi tồn chính thức | 2.000.000 | 2.000.000 | 4.000.000, sai |
| Hoàn nhập tạm nhưng chưa ghi đủ nguồn chính thức | 0 | 0 | 0, trạng thái chưa hoàn tất cần xử lý |

Chưa có bán/xuất dùng ở TM02 trong bài. Không giảm tồn sau nhận hoặc thay số tài sản bằng giá vốn của HH-08 từ ca khác.

## 9. Đối chiếu nội bộ sau điều chỉnh và theo dõi qua kỳ

### 9.1. Ba kiểm tra không thay thế nhau

| Kiểm tra | Câu hỏi | Kết quả cần đạt |
|---|---|---|
| Đối chiếu AR/AP | Hai bên ghi nghĩa vụ đối ứng đúng kỳ và đối tác chưa? | Tháng 06: 2.000.000 đối 2.000.000 |
| Đối chiếu hàng đang đi/đã nhận | 10 chiếc ở đâu, ai kiểm soát, đã khả dụng chưa? | 30/06 trên đường; 01/07 nhận đủ theo ca |
| Đối chiếu tài sản/G/L | Giá trị ghi đúng một lần ở nơi phù hợp chưa? | 2.000.000 tài sản, chuyển loại đúng, không nhân đôi |

Một công nợ khớp không chứng minh hàng tồn đã được ghi đủ. Một report transit về 0 không chứng minh invoice hoặc accrual đã được xử lý. Một G/L đúng tổng không chứng minh vendor subledger đúng.

### 9.2. Nếu dùng ICMR

SAP Intercompany Matching and Reconciliation có thể cung cấp matching theo item, reconciliation theo số dư và follow-up như adjustment/approval khi đã cấu hình. Cần xác nhận reconciliation case, matching method, data source và các app thực sự được triển khai.

Reconciliation Balances có các góc nhìn YTD/period và số đến lần matching gần nhất hoặc đến hiện tại. Amount type, currency và tiêu chí display group ảnh hưởng số được so. Vì vậy, lưu tiêu chí cùng kết quả, không chỉ ảnh đèn xanh. Xem [SAP Help — Reconciliation Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/68f41968f351435eb416acfecf8c4aa5.html).

Đối với IC-08:

1. Chọn đúng TM01 là leading unit và TM02 là partner, hoặc hướng ngược đã xác định.
2. Chọn display group AR đối AP/nghĩa vụ phù hợp.
3. Chọn tháng 06/2026 theo dữ liệu nguồn.
4. Xác nhận ledger/currency/amount field.
5. Đưa adjustment tạm đúng phạm vi dữ liệu vào đối chiếu.
6. Chạy/refresh theo quy trình.
7. Kiểm tra item mới sau last matching.
8. Truy từng assignment về chứng từ nguồn.
9. Ghi chênh cuối 0 và các việc còn mở qua tháng 07.

Nếu khoản tạm nằm ở một liability G/L chưa được data source/display group đọc, ICMR có thể vẫn báo lệch dù sổ kinh tế đã có adjustment. Không ép manual match để che thiếu phạm vi; sửa thiết kế reconciliation hoặc lập cầu nối được phê duyệt và ghi rõ giới hạn.

### 9.3. Match không đồng nghĩa hạch toán

Một assignment thủ công có thể gắn các item với reason và dẫn tới follow-up. Cần đọc trạng thái, không coi Assigned, Matched hoặc Closed là cùng ý nghĩa.

SAP mô tả Manage Assignments có khả năng chạy matching, gắn thủ công và theo dõi follow-up. Các trạng thái và hoạt động điều chỉnh/phê duyệt phụ thuộc reason/configuration. Vì vậy, việc chọn reference IC-08 trên màn hình không tự tạo tài sản hoặc AP còn thiếu. Xem [SAP Help — Manage Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/7570a4b5e63c4103bf947b7b9454d1e1.html).

Khi có adjustment tự động, lưu cả posting document và log; nếu cấu hình có reversal kỳ sau, kiểm tra reversal document đã tạo và ngày post thật. Log Success của một job không thay đối chiếu tài sản và công nợ cuối cùng. Tham khảo [SAP Help — Application Log: Automatic Adjustments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/8d2e28dfb0b1489f892b78743bdfc3f7.html).

Không bật automatic variance adjustment chỉ để xử lý IC-08 nếu dự án chưa thiết kế approval, mapping và reverse. Với một ca thủ công, vẫn có thể đối chiếu bằng bảng có kiểm soát và chứng từ thật.

### 9.4. Đối chiếu nếu không dùng ICMR

Lập bảng theo reference, không chỉ theo tổng số dư partner:

| Reference | Seller document | Buyer adjustment | Buyer final document | Currency | AR 30/06 | Nghĩa vụ 30/06 | Chênh | Trạng thái tháng 07 |
|---|---|---|---|---|---:|---:|---:|---|
| IC-08 | Điền số thật | Điền số thật | Chưa có tại mốc 30/06 | VND | 2.000.000 | 2.000.000 | 0 | Theo dõi nhận và reversal/chuyển loại |

Bảng cuối phải có owner, ngày trích xuất, các bộ lọc, người kiểm tra và version. Nếu có thêm giao dịch khác cùng partner, tách từng reference và trình tổng sau đó. Không ghép một AR khác bằng 2.000.000 với AP IC-08 chỉ để match amount.

Thông tin bảng theo dõi không thay bút toán ở sổ nguồn. Nếu TM02 chỉ điền cột AP bằng 2.000.000 trong bảng mà journal chưa post, kết quả chưa đạt yêu cầu.

### 9.5. Roll-forward qua tháng 07

Đối chiếu tháng 06 xong vẫn cần theo dõi đến khi nguồn tháng 07 kết thúc:

| Chỉ tiêu | Đầu kỳ 01/07 từ số chốt | Biến động hoàn nhập/nhận chính thức theo phương án B | Sau hoàn tất |
|---|---:|---:|---:|
| Hàng đang chuyển | 2.000.000 | −2.000.000 | 0 |
| Hàng tại kho | 0 | +2.000.000 | 2.000.000 |
| Nghĩa vụ tạm | 2.000.000 | −2.000.000 | 0 |
| AP chính thức | 0 | +2.000.000 | 2.000.000 |
| Tổng nghĩa vụ | 2.000.000 | 0 ròng | 2.000.000 |

Nếu chỉ xem phát sinh tháng 07, có thể thấy Nợ nghĩa vụ tạm và Có AP chính thức; cần cộng đúng opening balance, không kết luận “không có nợ vì tháng 07 net0”. Nếu chỉ xem tháng 06 thì AP tạm2.000.000 cần được liên kết tới tháng 07, không coi khoản tạm đã được thanh toán.

Không dùng việc hợp nhất AR/AP bằng 0 sau elimination làm dấu hiệu đã trả tiền hoặc hết nghĩa vụ ở sổ công ty.

### 9.6. Đối chiếu khác với loại trừ hợp nhất

IC-08 trước hết phải ghi đúng ở hai sổ riêng. Sau đó, cấp hợp nhất có thể thực hiện loại trừ số dư/giao dịch nội bộ theo thiết kế của tổ chức. Một bút toán elimination trên consolidation layer không sửa được source ledger TM02 đang thiếu hàng đang chuyển và AP nếu yêu cầu là đúng sổ công ty.

Không tính lợi nhuận nội bộ chưa thực hiện của IC-08 vì bài không cho giá vốn TM01. Giá bán2.000.000 không đủ xác định khoản phải loại trừ lợi nhuận. Nếu dự án cần bài hợp nhất, phải có cost basis và quy tắc riêng; không lấy giá mua100.000 của HH-08 làm cost của HH-IC.

## 10. Phê duyệt, khóa kỳ và phân quyền

### 10.1. Phân công cần kiểm chứng

| Vai trò | Việc cần thực hiện | Giới hạn cần giữ |
|---|---|---|
| Kho/bên giao | Xác nhận xuất và bàn giao thực tế | Không tự sửa thời điểm chuyển kiểm soát để khớp sổ |
| Kế toán TM01 | Xác nhận AR và partner/reference | Không đổi AR sang giao dịch khác để match |
| Kho/bên nhận | Xác nhận hàng đến ngày 01/07 và lượng nhận | Không tạo nhận vật lý ngày 30/06 khi chưa đến |
| Kế toán lập TM02 | Phân tích lệch, lập adjustment | Không tự phê duyệt nếu thiết kế yêu cầu độc lập |
| Người duyệt TM02 | Chấp nhận căn cứ, amount, kỳ và kế hoạch tháng 07 | Không duyệt chung một tổng chưa có danh sách |
| Người post/reversal | Thực hiện đúng chứng từ đã duyệt | Không post lại khi timeout chưa xác minh |
| Người quản lý kỳ | Đóng/mở kỳ theo thẩm quyền | Không mở lại tháng 06 không có quyết định |
| Functional/kiểm thử | Truy mapping, luồng tự động và ca âm | Không gán đã chạy khi mới đọc tài liệu |

Giá trị2.000.000 không tự quyết định cấp duyệt của mọi doanh nghiệp. Bài chỉ cho rằng kế toán TM02 đã phê duyệt điều chỉnh; khi triển khai cần đối chiếu ma trận thẩm quyền thực.

### 10.2. Trước khóa kỳ 06

Kiểm tra:

1. Adjustment đã post ở đúng company code và kỳ.
2. Số dư sau đã được đọc lại, không chỉ journal đang approved/draft.
3. AR/AP đối chiếu0 theo phạm vi đúng.
4. 10 chiếc có bridge logistics rõ và không available sớm ở kho nhận.
5. Chưa có source tháng 07 bị nhập lùi/điều chỉnh trùng.
6. Reversal/chuyển loại ngày 01/07 có owner và phương án.
7. Báo cáo snapshot cuối được lưu với timestamp.
8. Có post mới sau matching/trích xuất không.
9. Các ngoại lệ còn mở đã được người có thẩm quyền xử lý.
10. Kỳ được khóa bằng cơ chế và quyền đúng dự án.

Không dùng “kỳ đã đóng” làm lý do bỏ điều chỉnh đã được xác minh mà không có quyết định xử lý. Nếu phát hiện sau đóng, chủ kế toán phải quyết định cách sửa được hỗ trợ; Functional không tự mở kỳ hoặc đổi ngày để số lệch biến mất.

### 10.3. Ngày hệ thống nhận dữ liệu không thay ngày nhận thực

Nếu interface nhận GR ngày 02/07 nhưng bằng chứng kho nhận 01/07, phân biệt:

- Actual receipt event.
- Posting date được phê duyệt.
- Entry timestamp và độ trễ tích hợp.
- Kỳ tháng 07 đang mở.
- Tài sản/AP đã có ở cuối tháng 06 và phần tạm xử lý ra sao.

Tương tự, không dùng ngày hệ thống bên nhận tạo invoice 01/07 làm bằng chứng rằng quyền kiểm soát chỉ chuyển 01/07. Trong IC-08, điều kiện 30/06 đã được cho.

### 10.4. Khóa kỳ không thay kiểm soát chống trùng

Một adjustment 30/06 có thể đúng nhưng một source 01/07 vẫn tạo AP kép nếu không có lifecycle control. Kỳ06 bị khóa không tự ngăn duplicate kỳ 07.

Kiểm thử cần bao gồm:

- User lập có thể tự duyệt hoặc post không.
- Người xử lý tháng 07 có thấy adjustment tháng 06 không.
- Retry có nhận ra reversal/source đã hoàn thành không.
- Job tự động có dùng đúng reference/company/partner không.
- Có báo cáo pending adjustment chưa được nhận/hoàn nhập không.
- Có thể dùng amount bằng nhau nhưng khác reference để nhầm match không.

Không đặt một payment block rồi coi đã sửa AP kép. Payment block có thể ngăn chi sai trong khoảng xử lý nếu được duyệt, nhưng nghĩa vụ bị ghi đôi vẫn phải sửa.

## 11. Kịch bản kiểm thử thực hành

### 11.1. Thiết lập đúng mốc

Tái tạo IC-08 trong môi trường thử hoặc dùng dữ liệu đã có được phép:

- TM01 đã bàn giao và ghi AR 2.000.000 ngày 30/06.
- TM02 chưa ghi tài sản/AP trong source tháng 06.
- Lịch nhận chính thức ở 01/07.
- Không có adjustment khác cho IC-08.
- Chọn đúng HH-IC và10 chiếc.
- Ghi configuration/product/release trước thử.
- Lưu snapshot trước adjustment.

Không dùng ca HH-08 đã bán/trả/cước của TM-08 làm tồn nguồn cho HH-IC. Không đặt lại dữ liệu một giao dịch đang vận hành để khớp bài; chỉ dùng môi trường đào tạo được quản lý.

### 11.2. Chạy điều chỉnh cuối tháng

1. Đọc điều kiện chuyển kiểm soát và evidence 30/06.
2. Đối chiếu AR 2m/AP 0 trong tháng 06.
3. Kiểm tra SIT/accrual/adjustment tự động chưa có.
4. Lập adjustment TM02 và chuyển phê duyệt.
5. Dùng tài khoản đúng để post.
6. Readback document/date/partner/amount.
7. Chạy lại cùng report tháng 06.
8. Xác nhận GIT 2m, nghĩa vụ 2m và delta 0.
9. Lưu link kế hoạch tháng 07.

Khi môi trường tự ghi nhận đầy đủ theo quy trình SIT/advanced, dùng ca riêng để chứng minh không thêm adjustment. Không cưỡng ép một khoản tạm để làm bước thực hành giống mô tả.

### 11.3. Chạy nhận ngày 01/07

Chọn đúng phương án:

- Nếu nguồn chính thức sẽ ghiAP: hoàn nhập tạm đúng một lần rồi thực hiệnGR/IV theo luồng thực.
- Nếu chỉ chuyển loại và giữ nghĩa vụ: bảo đảm nguồn không tạoAP mới.
- Nếu nativeSIT: chạy bước nhận theo quy trình, không cộng journal ngoài vào tài sản.

Sau nhận đủ:

- Quantity10 tại kho đích theo chứng từ thật.
- GIT của IC-08 về0.
- Giá trị tài sản đối chiếu2m, không4m.
- Nghĩa vụ2m duy nhất.
- Reversal/temp/source có link.
- Không có thanh toán hoặc bù trừ ngoài dữ kiện.
- Report tháng 06 vẫn thể hiện bút toán chốt đúng, không bị xóa lịch sử.

### 11.4. Kiểm thử gửi lại và lỗi giữa chừng

Gửi lại cùng request chỉ nên trả/giữ trạng thái đã có theo thiết kế, không tạo thêm10 chiếc hoặcAP 2m. Thử tách:

1. Adjustment 30/06 đãpost nhưng mất phản hồi.
2. Reversal 01/07 đãpost nhưng nguồn nhận chưa chạy.
3. GR đãpost, invoice chưapost.
4. Invoice tự sinh đãpost nhưng UI chưa nhận status.
5. Thông điệp nhận hàng được gửi lại.
6. Matching chạy lại sau adjustment.
7. Automatic adjustment và manual journal cùng được đề nghị.

Mỗi trường hợp cần tra backend trước retry. Không gửi lại toàn bộ chuỗi khi chỉ một bước lỗi, vì các bước đã thành công có thể bị nhân đôi.

### 11.5. Khi hàng chưa đến như kế hoạch

Nếu thử riêng việc nhận 01/07 bị trì hoãn, không giữ kết luận “đã vào kho” của ca chính. Cần kiểm tra lượng vẫn trên đường, tài sản thuộc bên nhận theo điều kiện và tình trạng phần tạm.

Một scheduled reversal chạy trước khi nguồn chính thức có thể tạo khoảng thiếu tài sản/nghĩa vụ. Phải báo owner và có quyết định xử lý tạm tiếp theo phù hợp; không tự tái tạo cùng journal nhiều lần hoặc để thiếu vì cho rằng tháng 06 đã đóng.

Đây là ca âm độc lập, không thay dữ kiện nhận 01/07 của bài chính.

## 12. Ma trận kiểm thử

| Mã | Mục tiêu | Ca/hành động | Kết quả cần chứng minh |
|---|---|---|---|
| IC-01 | Đúng cặp company | Xác nhận TM01/TM02, partner và material | Không nhầm company code/partner |
| IC-02 | Điều kiện control | Đọc evidence bàn giao 30/06 | Mốc chuyển kiểm soát được chấp nhận |
| IC-03 | AR bên giao | Đọc AR 2m ngày 30/06 | Đúng reference IC-08, currency, partner |
| IC-04 | Trạng thái nhận bên mua | Đọc TM02 trước adjustment | Chưa có tài sản/AP trùng trong ca |
| IC-05 | Native SIT | Đọc transit/valuation tại TM02 | Không bổ sung khi hệ thống đã ghi đủ |
| IC-06 | Lệch cutoff | So AR/AP cùng mốc06 | Delta2m trước adjustment |
| IC-07 | Adjustment đủ scope | Lập/post TM02 2m | GIT/asset và nghĩa vụ 2m, delta 0 |
| IC-08 | Approval | Thử user lập/post trước duyệt | Bị chặn hoặc lỗ hổng được ghi |
| IC-09 | Kỳ | Post date 30/06, period06 | Đúng kỳ, không đổi ngày tùy ý |
| IC-10 | Reference | Tìm IC-08 theo source/item/partner | Link hai bên ổn định, không match nhầm |
| IC-11 | Anti-duplicate | Có adjustment draft/posted/auto job | Không post hai lần |
| IC-12 | Retry timeout | Mất phản hồi sau adjustment | Readback commit trước retry |
| IC-13 | Phương án A | Giữ AP và chuyển loại 01/07 | GIT 0, tồn 2m, AP duy nhất2m |
| IC-14 | Phương án B | Reversal tạm rồi GR/IV chính thức | AP tạm0, AP chính thức2m, không kép |
| IC-15 | GR/IR | Kiểm tra nguồn post theo bước | Phân biệt GR/IR với AP |
| IC-16 | Native advanced | Đọc value chain/ToC nếu bật | Không thêm journal ngoài dòng đã ghi |
| IC-17 | ICMR | Reconciliation Balance/Assignments | Source records khớp đúng group/currency |
| IC-18 | Consolidation | So source ledger và elimination | Không dùng loại trừ thay source adjustment |
| IC-19 | Nhận trễ | Delayed 01/07 | Tài sản/obligation vẫn theo control, transit còn đúng |
| IC-20 | Đóng kỳ | Snapshot/reopen/error | Owner và quy trình xử lý rõ |
| IC-21 | Partner thiếu | Bản ghi thiếu trading partner | Không match vào empty partner để che lỗi |
| IC-22 | Currency/amount | Cùng VND, amount2m | Không chênh do amount type/ledger khác |
| IC-23 | Ghi ngày 01/07 | Chuyển loại hoặc GR/IV đúng đường | Chỉ một lifecycle tài sản/AP |
| IC-24 | Kết thúc | Đối chiếu quantity/value/AP | 10 chiếc, transit0, nghĩa vụ duy nhất2m |

“PASS” cần số chứng từ và trạng thái thật. “BLOCKED” khi thiếu quyền/dữ liệu/thiết kế, “FAIL” khi hệ thống tạo duplicate hoặc hạch toán sai kỳ/phạm vi sau khi điều kiện test hợp lệ.

### 12.1. Bộ bằng chứng tối thiểu

1. Mapping company code/partner/material.
2. Contract/condition và evidence bàn giao 30/06.
3. Delivery/GI/source AR.
4. TM02 report trước adjustment.
5. Adjustment approval, journal và posted status.
6. GIT/valuation/quantity bridge.
7. Report AR/AP sau adjustment.
8. Reversal/source GR/IV ngày 01/07.
9. Final stock, GIT, AP và FI docs.
10. ICMR report/log hoặc bảng manual có version.
11. Kỳ, ledger, currency, cutoff, extraction timestamp.
12. Quyền, audit log, retry/interface log.
13. Ngoại lệ còn mở và owner.
14. Biên bản không tự cộng các nhánh HH-08/PO-08.

Một screenshot chỉ có amount2m không đủ. Cần thấy đối tác, company, ngày, reference hoặc có tài liệu liên kết không thể nhầm.

### 12.2. Mẫu biên bản đối chiếu IC-08

| Trường | Giá trị cần điền |
|---|---|
| Case/reference | IC-08 và chứng từ thật |
| Leading/partner company | TM01/TM02 thực |
| Material/quantity | HH-IC/10 chiếc |
| Control cutoff | 30/06, giờ và evidence |
| AR TM01 at cutoff | 2.000.000 |
| TM02 asset in transit | 2.000.000 sau adjustment |
| TM02 obligation | 2.000.000 |
| Delta | 0 sau chuẩn hóa dấu |
| Adjustment doc | Số/năm, posting date, approver |
| 01/07 route | A/B/native SIT |
| Reversal/source docs | Liên kết thật |
| Final stock/GIT | 10 tại kho, GIT 0 hoặc trạng thái thực |
| Final AP | Một khoản2.000.000 |
| Payment | Không có trong phạm vi bài |
| Open issues | Owner, hạn, trạng thái |
| Kết luận | PASS/FAIL/BLOCKED |

## 13. Chẩn đoán sai lệch

| Hiện tượng | Kiểm tra đầu tiên | Hướng xử lý |
|---|---|---|
| AR có, AP không | Cùng cutoff/partner/reference chưa | Phân loại timing hoặc sai đối tác |
| Hai bên cùng amount nhưng khác quantity | UoM, quantity, partial delivery | Không match chỉ amount |
| TM02 đã có SIT 2m | Native process đã ghi asset/AP? | Không bổ sung thủ công |
| Adjustment2m post nhưng source 01/07 cũng AP 2m | Phương án A/B có trộn không | Reversal/điều chỉnh đúng một lifecycle |
| AP 4m sau nhận | Có tạm2m và chính thức2m cùng tồn | Truy docs và xử lý duplicate |
| GIT 0 nhưng chưa có tồn | Reclass/GR bước nào thiếu | Không tạo quantity bằng journal |
| Tồn10 nhưng AP 0 | GR/IR/invoice chưa ghi hoặc source khác | Đọc GR/IR và nghĩa vụ thực |
| Tài sản4m sau nhận | Journal tạm vẫn ghi asset cùng tồn chính thức | Hoàn nhập/loại đúng một lần |
| AR/AP lệch4m | Đang trừ số signed sai dấu | Chuẩn hóa AR/AP về độ lớn/hướng |
| ICMR báo0 nhưng source TM02 thiếu | Display group không đọc accrual | Sửa data source/cầu nối, không coi đã ghi |
| ICMR báo lệch sau adjustment | Kỳ/currency/partner/filter khác | Cùng cutoff, amount type, currency |
| Matching gán nhầm giao dịch | Match theo amount/text rộng | Khóa reference/source/item |
| Invoice ngày 01 tạo AP trước reversal | Job order không kiểm soát | Thiết kế dependency/idempotency |
| Reversal tự chạy khi hàng chưa đến | Lịch reversal không theo điều kiện | Owner xử lý, không post lại hàng loạt |
| Bàn giao không chứng minh control | Thiếu contract/evidence | Giữ trạng thái chờ xác minh, không kết luận kỳ |
| Ghi ngày 30 ở TM02 dù hàng chưa đến | Nhầm actual receipt với accounting control | Tách control, physical, posting |
| Dùng transfer cùng company code | Sai mô hình AR/AP intercompany | Chọn quy trình cross-company phù hợp |
| G/L tổng khớp nhưng supplier subledger lệch | Post vào reconciliation G/L rời | Sửa đúng subledger/bridge |
| Đối tác trống | Partner derivation thiếu | Bổ sung master/config, không match empty |
| Amount đúng nhưng currency khác | Transaction/company/global currency | Quy đổi và cùng amount type |
| AP có hai invoice số khác | Retry/new invoice không idempotent | Dừng payment, trace source, reverse đúng |
| Kỳ06 đã đóng | Adjustment không post được | Chủ kế toán quyết định open period/approved date |

### 13.1. Mẫu mô tả lỗi

Không ghi:

> Intercompany lệch 2 triệu.

Ghi:

> IC-08, TM01/TM02, HH-IC 10EA, control 30/06. AR TM01 document[...] posted2.000.000 VND ngày 30/06. TM02 report tại cutoff chưa có asset/AP; không thấy receiving SIT hoặc adjustment. Source schedule ghi GR/AP 01/07. Delta chuẩn hóa AR−AP=2.000.000. Đề xuất adjustment TM02 đang chờ approval; chưa post nguồn nhận. Kết luận BLOCKED cho bước khóa kỳ, owner kế toán TM02.

Sau adjustment, nếu ICMR vẫn lệch:

> Source TM02 journal[...] đã posted2.000.000 ngày 30/06, nhưng Reconciliation Balances case[...] vẫn báo delta 2.000.000. Data source/display group hiện chỉ đọc supplier AP subledger, chưa đọc accrual G/L. Không manual match để đóng; cần owner ICMR sửa scope hoặc cung cấp cầu nối được duyệt.

## 14. Bài tập tự giải

### Bài 1 — Điều kiện thuộc kỳ nào?

IC-08 bàn giao nhà vận tải 30/06, TM02 nhận 01/07. Theo dữ kiện bài, phần tài sản và nghĩa vụ của TM02 nằm ở kỳ nào? Vì sao không chỉ chờ GR 01/07?

### Bài 2 — Tính chênh cutoff

AR TM01 2.000.000, TM02 AP 0, cùng reference/partner/currency. Tính delta theo bảng bài. Nếu raw AP có dấu Có−2.000.000, cần chuẩn hóa thế nào?

### Bài 3 — Adjustment cuối tháng

Lập bút toán kinh tế minh họa ở TM02 và nêu 5 bằng chứng trước khi post. Có tạo 10 chiếc unrestricted-use tại kho không?

### Bài 4 — Native SIT đã có

Report TM02 đã có receiving SIT 10 chiếc/2.000.000 và AP nội bộ2.000.000 tại 30/06, dù UI kho chưa nhận. Có post thêm adjustment bài không? Cần kiểm tra gì?

### Bài 5 — AP kép

Sau adjustment 30/06, source GR/IV 01/07 tạo thêm AP 2.000.000. Tổng AP 4.000.000. Nêu phương án xử lý và vì sao không xóa dòng bất kỳ khỏi report.

### Bài 6 — Chọn phương án ngày 01/07

Khi quy trình chính thức có AP, chọn phương án A hay B? Mô tả thứ tự tổng quát và kết quả AP/tài sản cuối.

### Bài 7 — GR/IR

Giải thích vì sao GR 01/07 có thể ghi GR/IR chứ chưa phải AP. Khi nào invoice receipt tạo vendor/intercompany payable?

### Bài 8 — ICMR và source ledger

ICMR balance0 nhưng source TM02 chưa có asset/AP. Có thể đóng kiểm soát source không? Cần kiểm tra display group/data source nào?

### Bài 9 — Control versus physical

Người dùng nói “hàng chưa vào kho nên TM02 chưa có gì ngày 30/06”. Hãy chỉ ra điểm sai theo điều kiện IC-08 và dữ liệu cần lưu.

### Bài 10 — Partner/reference trống

AR và AP cùng2.000.000 nhưng AP partner trống, material khác HH-IC. Có nên manual match theo amount không? Nêu kiểm tra.

### Bài 11 — Retry

Adjustment timeout sau khi bấm post. Người dùng muốn post lại; source GR 01/07 cũng đã được gửi. Nêu thứ tự tra cứu.

### Bài 12 — Kỳ đóng

Phát hiện lệch lúc 01/07 sau khi kỳ 06 đóng. Nêu các quyết định kế toán cần có trước khi ghi ngày 01/07 hoặc mở kỳ 06.

### Bài 13 — Kiểm tra quantity

Report cuối tháng có 10 chiếc transit nhưng delivery chỉ ghi8 chiếc. AR vẫn2.000.000. Có thể bổ sung asset 2m không? Cần xử lý quantity/value thế nào?

### Bài 14 — Chênh currency

AR TM01 là2.000.000 VND, AP TM02 là tương đương2.000.000 nhưng ghi theo currency khác và tỷ giá khác. Nêu cách chuẩn hóa, không tự coi là zero.

### Bài 15 — Giá vốn chưa biết

IC-08 có giá billing2m nhưng không có cost TM01. Có được tính lợi nhuận nội bộ để loại trừ hợp nhất không? Cần dữ kiện nào?

### Bài 16 — Nhận hàng trễ

Reversal tạm 01/07 chạy trước, nhưng hàng tới03/07. Nêu trạng thái cần theo dõi và vì sao không tự post lại adjustment tháng 06.

### Bài 17 — Mô hình khác

Môi trường dùng direct transfer company-code clearing, không có AR/AP nội bộ cho IC-08. Có thể áp nguyên bài adjustment2m vào không? Nêu cách xác nhận thiết kế.

### Bài 18 — Approval bypass

User lập adjustment cũng có quyền post, nhưng hồ sơ chưa được trưởng kế toán duyệt. Ca kiểm thử phải kết luận gì nếu post thành công?

### Bài 19 — Báo cáo tháng 07

Sau phương án B, tháng 07 có reversal tạm−2m và AP chính thức+2m. Nếu chỉ nhìn net movement0, có thể kết luận AP không đổi không? Vì sao?

### Bài 20 — Đóng hồ sơ

Nêu tối thiểu 10 trường cần có trong hồ sơ đóng IC-08 để truy được từ chuyển kiểm soát đến một AP duy nhất.

## 15. Gợi ý đáp án

### Đáp án 1

Theo điều kiện bài, quyền kiểm soát chuyển khi bàn giao cho nhà vận tải 30/06. Vì vậy TM02 cần ghi hàng đang chuyển và nghĩa vụ nội bộ trong kỳ 06, dù hàng chưa unrestricted tại kho. Chờ GR 01/07 sẽ làm sai cutoff và bỏ sót tài sản/nghĩa vụ ở ngày chốt.

### Đáp án 2

Delta theo độ lớn AR−AP =2.000.000−0=2.000.000. Nếu raw AP có dấu Có−2.000.000, tổng signed AR + AP = +2.000.000 + (−2.000.000)=0 sau khi AP được ghi. Không trừ raw signed AP khỏi AR rồi gọi là4.000.000.

### Đáp án 3

Nợ hàng đang chuyển2.000.000/Có nghĩa vụ nội bộ2.000.000 tại TM02, theo tài khoản được duyệt. Bằng chứng gồm control date, AR nguồn, source/reference/quantity, report TM02 trước adjustment, không có SIT/AP đã ghi, approval/kỳ/currency và quyền post. Journal thuần tài chính không tạo 10 chiếc unrestricted tại kho.

### Đáp án 4

Không post thêm. Trước hết truy native SIT, asset value, AP, partner/reference và trạng thái giao dịch. Nếu đã đủ tài sản/nghĩa vụ cho IC-08 tại 30/06, chỉ cần đối chiếu. Nếu chỉ có một mặt hoặc amount khác, điều chỉnh phần thiếu thực tế, không bổ sung trọn2m.

### Đáp án 5

Dừng xử lý thanh toán/đóng nghĩa vụ kép, truy adjustment 30/06 và source invoice/GR 01/07. Chọn phương án được duyệt: hoàn nhập adjustment tạm trước khi giữ AP chính thức, hoặc loại bỏ source duplicate theo chức năng được hỗ trợ nếu source sai. Không xóa dòng report; giữ lịch sử chứng từ và link reversal.

### Đáp án 6

Chọn B khi nguồn chính thức sẽ tạo AP. Hoàn nhập adjustment tạm đúng một lần, sau đó chạy GR/IR/IV chính thức theo quy trình. Kết quả tài sản tại kho2m, GIT 0 và một AP 2m. Không chạy thêm chuyển loại A.

### Đáp án 7

GR thường đối ứng tồn/GR/IR; invoice receipt mới đối ứng GR/IR với vendor/intercompany payable. Phải đọc luồng thực tế vì auto/ERS/advanced process có thể khác; không gọi GR đã tạo AP nếu chưa thấy chứng từ nghĩa vụ.

### Đáp án 8

Không. ICMR là lớp đối chiếu/matching và có thể không đọc tài khoản accrual hoặc source data cần thiết. Phải kiểm tra source TM02, data source/display group, partner/reference, currency/period và journal. Chỉ đóng source khi sổ chi tiết đã đúng; ICMR phải giải thích được vì sao zero.

### Đáp án 9

Điều kiện bài chuyển control 30/06 khi bàn giao nhà vận tải; physical receipt 01/07 là mốc khác. Cần lưu contract/approval, evidence bàn giao, delivery/GI, quantity10, AR, transit value và kế hoạch nhận. Hàng chưa unrestricted không có nghĩa TM02 không có tài sản.

### Đáp án 10

Không manual match theo amount. Kiểm tra partner derivation, material, source/reference, company code, quantity, invoice type và xem AP trống có phải lỗi master/interface. Ghi nhận exception hoặc sửa dữ liệu rồi match đúng; không dùng empty partner để che.

### Đáp án 11

Tra adjustment status, document/log, source GR/IV status, GIT/AP, interface queue và reference IC-08. Xác định commit/retry trước khi post lại. Nếu source đã tạo AP, dừng tạo adjustment và xử lý duplicate theo phương án được duyệt.

### Đáp án 12

Chủ kế toán phải quyết định việc mở lại kỳ tháng 06 hoặc phương án sửa kỳ đã đóng theo chính sách và chức năng hỗ trợ. Không tự ghi ngày 01/07 rồi gọi đó là adjustment đã vào tháng 06. Cần kiểm tra báo cáo đã phát hành, trạng thái reversal/GR/IV ngày 01/07 và ảnh hưởng ledger/đối chiếu. Kỳ đặc biệt không phải cách mặc định để sửa cutoff giữa tháng 06 và tháng 07.

### Đáp án 13

Không bổ sung asset 2m nguyên vẹn khi quantity chỉ8. Phải điều tra thiếu2 chiếc, giá trị tương ứng, điều kiện invoice/AR và quyền control. Tách shortage/claim/partial delivery; điều chỉnh amount theo giao dịch thật và phê duyệt, không làm quantity10 từ số không khớp.

### Đáp án 14

Chuẩn hóa cùng transaction/company code/global currency theo report và tỷ giá có hiệu lực; kiểm tra amount type và date. Chỉ kết luận zero sau khi chênh do currency được giải thích và cùng quantity/reference. Không bù chênh tỷ giá bằng manual match.

### Đáp án 15

Không. Cần cost basis TM01, transfer price/policy, cost component và quy tắc consolidation/elimination. Giá billing2m chỉ cho AR/AP, không đủ tính lợi nhuận nội bộ chưa thực hiện.

### Đáp án 16

Theo dõi hàng đang chuyển và nghĩa vụ thực còn thiếu, owner nhận hàng và trạng thái reversal. Không tự post lại adjustment tháng 06 nếu reversal đã chạy; chờ/ghi nhận theo quy trình đã duyệt, bảo toàn một nghĩa vụ và một tài sản cuối cùng.

### Đáp án 17

Không áp nguyên. Xác nhận mô hình direct transfer, company-code clearing, có/không AR/AP nội bộ, transfer price và tài liệu thiết kế. Nếu không có AR/AP, đối chiếu theo clearing/stock transfer, không tạo vendor payable tạm không thuộc mô hình.

### Đáp án 18

Kết luận FAIL kiểm soát phân quyền nếu thiết kế yêu cầu approval trước post. Lưu số chứng từ, user, thời điểm, scope và quyền. Không xóa post; dừng bước tiếp theo, xử lý reversal/điều chỉnh theo quy trình và sửa role/control.

### Đáp án 19

Không. Net movement0 chỉ cho thấy −2m tạm +2m chính thức bù trong tháng 07. Nghĩa vụ cuối vẫn một AP 2m; cần xem opening, reversal, source AP và reconciliation. Không gọi AP bằng0.

### Đáp án 20

Có thể gồm: reference IC-08; company code/partner; material/quantity/UoM; control condition/evidence; source delivery/GI/AR; TM02 pre-state; adjustment approval/doc/date; ledger/currency/period; GIT/asset bridge; reversal/source GR/IV; final stock/GIT/AP; ICMR/bảng đối chiếu; retry/log; người/owner; open issues; timestamp snapshot.

## 16. Tiêu chí hoàn thành và báo cáo kết quả

Một bộ kết quả đủ để đánh giá cần trả lời được:

1. TM01/TM02 ánh xạ đến đúng company code và đối tác nội bộ nào.
2. Điều kiện chuyển kiểm soát ngày 30/06 được chứng minh bằng tài liệu/sự kiện nào.
3. Tại cutoff, 10 chiếc HH-IC nằm ở đâu về mặt vật lý và được quản lý thế nào trong hệ thống.
4. AR 2.000.000 của TM01 có đúng reference/partner/currency/kỳ không.
5. TM02 đã có gì trước adjustment, kể cả SIT, accrual và nguồn tự động.
6. Adjustment còn thiếu đã được duyệt và post vào đúng phạm vi nào.
7. Chênh đối chiếu tháng 06 đã về 0 bằng chứng từ nào.
8. Ngày 01/07 dùng phương án chuyển loại, hoàn nhập/ghi chính thức hay native SIT.
9. Tài sản cuối của IC-08 chỉ ghi một lần, transit về 0 sau nhận đủ.
10. Nghĩa vụ cuối chỉ có một khoản 2.000.000, có lifecycle rõ của phần tạm.
11. Report source và ICMR/bảng đối chiếu dùng cùng cutoff và có theo dõi posting mới.
12. Những bước chưa thực thi hoặc ngoại lệ còn mở có owner.

Mẫu kết luận sau khi có kết quả thực:

> IC-08, 10 chiếc HH-IC, giá trị 2.000.000 VND, đã chuyển kiểm soát ngày 30/06 theo [bằng chứng]. AR TM01 [chứng từ] thuộc kỳ tháng 06. TM02 trước bổ sung thiếu [tài sản/nghĩa vụ]; adjustment [chứng từ] ngày 30/06 đã được [người duyệt] phê duyệt và post. Đối chiếu cùng kỳ/partner/currency có chênh 0. Ngày 01/07, [phương án và chứng từ] đưa hàng vào kho và xử lý phần tạm; tài sản của lô 2.000.000, hàng đang chuyển 0, nghĩa vụ duy nhất 2.000.000. Các việc chưa hoàn tất: [ghi rõ].

Nếu mới hoàn thành đọc tài liệu hoặc lập draft journal, không dùng kết luận “đã post”. Nếu chỉ khớp AR/AP nhưng chưa nhận hàng, giữ trạng thái theo dõi logistics mở. Nếu tài sản/phải trả tạm còn cùng bản chính thức, không báo PASS chỉ vì một bảng reconciliation đã được đánh dấu hoàn tất.

Bài không yêu cầu trả tiền hoặc tính lợi nhuận của TM01. Không mở rộng kết quả IC-08 sang bộ kiểm soát HH-08/KH-08 hay bảng vốn lưu động độc lập.

## 17. Tài liệu tham khảo

Các tài liệu SAP dưới đây hỗ trợ phân biệt quy trình và chứng từ. Điều kiện chuyển kiểm soát ngày 30/06, số lượng 10 và giá trị 2.000.000 là dữ kiện của IC-08; chúng không được suy ra từ các ví dụ sản phẩm trong nguồn.

- [SAP Help — Valuated Stock in Transit](https://help.sap.com/docs/SAP_ERP/96bf9ad642cf4b26a29595e3d573fb8c/ee045184edf24e15928397fc12b6296e.html): theo dõi lượng/giá trị đang chuyển và các điểm transfer of title trong quy trình được hỗ trợ.
- [SAP Help — Stock Transfer Procedure for Cross-Company-Code Stock Transfer](https://help.sap.com/docs/SAP_ERP/b704a8db767040a08100adc846218964/9993b853dcfcb44ce10000000a174cb4.html): phân biệt các biến thể chuyển liên company code, clearing và delivery/billing.
- [SAP Help — Advanced Intercompany Stock Transfer](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/af9ef57f504840d2b81be8667206d485/136b810e1bf44faa991bd6b7bae14c50.html): chuỗi purchase order, delivery, SIT, transfer of control, billing và supplier invoice.
- [SAP Help — Setting Up Advanced Intercompany Stock Transfer](https://help.sap.com/docs/PRODUCT_ID/0e602d466b99490187fcbb30d1dc897c/b6d480858e9042d2a2493c447637b2c6.html): điều kiện setup của quy trình advanced; không mặc định đã bật trong mọi hệ thống.
- [SAP Help — Transfer of Control of Goods](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/1c91cea6720e484d914f8fc36fca84eb.html): các trường planned/actual transfer of control trong value chain tương ứng.
- [SAP Help — Important Accounts for Invoice Verification](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/2d70b6531de6b64ce10000000a174cb4.html): vai trò GR/IR và tài khoản nhà cung cấp, phân biệt ghi nhận nghĩa vụ với thanh toán.
- [SAP Help — Reversing Journal Entries](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/a580d1538cdf4608e10000000a174cb4.html): điều kiện reversal và việc xử lý chứng từ MM bằng chức năng của thành phần nguồn.
- [SAP Help — Reconciliation Balances](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/68f41968f351435eb416acfecf8c4aa5.html): period/YTD, amount type, currency và các mốc matching/current data.
- [SAP Help — Manage Assignments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/7570a4b5e63c4103bf947b7b9454d1e1.html): matching, manual assignment và các hoạt động tiếp theo theo cấu hình.
- [SAP Help — Application Log: Automatic Adjustments](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/4ebf1502064b406c964b0911adfb3f01/8d2e28dfb0b1489f892b78743bdfc3f7.html): log adjustment/reversal và cách nhận biết thành công, lỗi hoặc không cần post.
- [SAP Help — Reconciliation Case](https://help.sap.com/docs/sap_s4hana_cloud/0fa84c9d9c634132b7c4abb9ffdd8f06/896c9e2bb0124e2dbe03eed2b7e73fa4.html): display group và cặp AR/AP trong reconciliation.
- [SAP Help — Reconciliation Status Overview](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e6966fee22854129a6f34b25f99f777a.html): phân biệt item matching, balance status, close status và posting mới sau lần matching.

Khi chuyển thành kịch bản dự án, chọn tài liệu đúng sản phẩm/release, đính kèm bảng ánh xạ và bằng chứng thực thi. Mỗi kết luận về cutoff, tài sản và công nợ phải truy được đến chứng từ hai bên, điều kiện kiểm soát và cách xử lý sang kỳ sau.
