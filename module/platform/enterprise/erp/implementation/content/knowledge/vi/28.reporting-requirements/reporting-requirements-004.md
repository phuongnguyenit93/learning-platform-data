# Drill-down từ tổng hợp đến chứng từ và nguồn phát sinh

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt drill-down, drill-through, roll-up, slice, dice và filter trong báo cáo ERP.
2. Thiết kế đường đi từ KPI tổng hợp qua các chiều phân tích đến giao dịch, chứng từ và nguồn dữ liệu phát sinh.
3. Xác định grain, measure, dimension, bộ lọc, quy tắc tổng hợp và thời điểm chốt để số liệu ở các cấp nhất quán.
4. Thiết kế khả năng truy vết dữ liệu (data lineage) từ số liệu báo cáo về chứng từ ERP và hệ thống nguồn.
5. Bảo đảm drill-down kế thừa quyền dữ liệu, quyền trường, phạm vi tổ chức và chính sách xuất tệp.
6. Đối soát số tổng hợp với chi tiết, xử lý dữ liệu đến muộn, điều chỉnh, hủy và khác biệt giữa các kỳ.
7. Viết yêu cầu, tiêu chí nghiệm thu và test case cho báo cáo có khả năng điều tra từ tổng quan đến nguồn phát sinh.

Bài thuộc chương **Báo cáo và thông tin** của module **ERP_IMPLEMENTATION**. Triển khai ERP không kết thúc khi các phân hệ tạo được giao dịch. Doanh nghiệp còn cần báo cáo để theo dõi vận hành, kiểm soát tài chính và ra quyết định. Khi một KPI cho thấy doanh thu giảm hoặc tồn kho tăng, người dùng phải lần theo các chiều phân tích để tìm khu vực, sản phẩm, khách hàng, đơn hàng, hóa đơn và chứng từ nguồn tạo nên con số đó. Khả năng này được gọi là drill-down và drill-through. Nếu đường truy vết không được thiết kế ngay từ yêu cầu dữ liệu, người dùng có thể thấy tổng số nhưng không giải thích được số liệu đến từ đâu, vì sao khác sổ cái hoặc giao dịch nào cần xử lý.

## 1. Từ báo cáo tổng hợp đến nguồn phát sinh

### 1.1. Drill-down là gì?

**Drill-down** là thao tác đi từ mức tổng hợp cao xuống mức chi tiết hơn trong cùng một mô hình phân tích, thường bằng cách mở rộng một chiều phân cấp.

Ví dụ:

**Doanh thu toàn công ty → Doanh thu theo vùng → Doanh thu theo chi nhánh → Doanh thu theo khách hàng → Doanh thu theo đơn hàng.**

Người dùng giữ ngữ cảnh phân tích hiện tại và chọn một nhánh để xem chi tiết hơn. Nếu đang xem doanh thu quý 2 của pháp nhân TM01, khi drill-down vào vùng miền Bắc, hệ thống phải giữ kỳ quý 2 và pháp nhân TM01; chỉ thêm điều kiện vùng miền Bắc.

### 1.2. Drill-through là gì?

**Drill-through** là chuyển từ một số liệu hoặc nhóm dữ liệu trong báo cáo sang danh sách bản ghi nghiệp vụ/chứng từ hỗ trợ số liệu đó.

Ví dụ:

**Doanh thu chi nhánh Hà Nội 4,8 tỷ → Danh sách hóa đơn bán → Hóa đơn INV-001 → SO-001 và phiếu giao hàng DN-001.**

Drill-through thường mở một báo cáo chi tiết hoặc màn hình chứng từ. Nó cần khóa tham chiếu để nối dòng tổng hợp với bản ghi gốc, đồng thời phải áp dụng quyền truy cập tương ứng.

### 1.3. Phân biệt các thao tác phân tích

| Thao tác | Ý nghĩa | Ví dụ |
|---|---|---|
| **Drill-down** | Đi xuống cấp chi tiết hơn trong phân cấp | Năm → quý → tháng |
| **Drill-through** | Mở bản ghi/chứng từ nguồn của số liệu | KPI doanh thu → danh sách invoice |
| **Roll-up** | Tổng hợp ngược lên cấp cao hơn | Tháng → quý → năm |
| **Slice** | Cố định một giá trị của một chiều | Chỉ xem pháp nhân TM01 |
| **Dice** | Chọn một tập con trên nhiều chiều | TM01, miền Bắc, quý 2, nhóm hàng A |
| **Filter** | Giới hạn tập dữ liệu theo điều kiện | Trạng thái hóa đơn = Posted |
| **Pivot** | Đổi chiều hiển thị hàng/cột | Vùng ở hàng, tháng ở cột |

Không nên gọi mọi thao tác mở danh sách là drill-down. Một màn hình chuyển sang module khác theo mã chứng từ thường là drill-through; một thao tác mở rộng từ năm xuống quý là drill-down.

### 1.4. Vì sao đường truy vết quan trọng?

Người dùng báo cáo thường cần trả lời ba lớp câu hỏi:

1. **Điều gì đang xảy ra?** KPI tổng hợp cho biết doanh thu, chi phí, tồn kho, công nợ hoặc năng suất.
2. **Xảy ra ở đâu/với ai/khi nào?** Chiều phân tích giúp cô lập pháp nhân, vùng, kho, sản phẩm, khách hàng, nhà cung cấp, thời gian hoặc trạng thái.
3. **Giao dịch nào tạo ra kết quả?** Chứng từ và nguồn phát sinh cho phép xác minh, xử lý ngoại lệ và truy trách nhiệm.

Nếu thiếu lớp thứ ba, báo cáo chỉ giúp nhận biết vấn đề mà không giúp điều tra. Nếu thiếu lớp thứ nhất, người dùng phải tự cộng nhiều danh sách chi tiết và khó thấy xu hướng. Một báo cáo tốt phải kết nối cả ba lớp.

## 2. Xác định cấu trúc phân tích

### 2.1. Measure, dimension và hierarchy

- **Measure (chỉ tiêu đo):** số lượng hoặc giá trị được tính, ví dụ doanh thu thuần, số đơn, số lượng giao, giá trị tồn kho, số dư công nợ.
- **Dimension (chiều phân tích):** thuộc tính dùng để nhóm/lọc, ví dụ thời gian, pháp nhân, chi nhánh, kho, khách hàng, sản phẩm, tài khoản kế toán.
- **Hierarchy (phân cấp):** thứ tự cấp trong một chiều, ví dụ năm → quý → tháng → ngày hoặc tập đoàn → pháp nhân → chi nhánh.
- **Grain (độ hạt):** mức chi tiết thấp nhất của một bản ghi trong tập dữ liệu, ví dụ một dòng hóa đơn hoặc một dòng giao hàng.

Trước khi xây drill-down, phải xác định grain. Nếu bảng doanh thu có một dòng cho mỗi dòng hóa đơn, số tiền ở grain đó có thể cộng theo tháng, khách hàng và sản phẩm. Nếu bảng đã tổng hợp theo tháng và sản phẩm, không thể drill-through tới từng dòng hóa đơn nếu không có liên kết tới dữ liệu chi tiết khác.

### 2.2. Ví dụ phân cấp chiều thời gian

| Cấp | Ví dụ | Câu hỏi |
|---|---|---|
| Năm | 2026 | Kết quả cả năm ra sao? |
| Quý | Q1, Q2, Q3, Q4 | Quý nào thay đổi? |
| Tháng | 01–12 | Tháng nào tạo biến động? |
| Ngày | 01/06/2026 | Ngày nào có giao dịch bất thường? |
| Chứng từ/thời điểm | Invoice, delivery, posting timestamp | Giao dịch cụ thể nào tạo ra số liệu? |

Chiều thời gian cần quy định rõ ngày nghiệp vụ, ngày chứng từ, ngày ghi sổ và múi giờ. Một hóa đơn lập ngày cuối tháng nhưng ghi sổ vào kỳ sau có thể thuộc hai cách phân tích khác nhau; báo cáo phải nói rõ đang dùng ngày nào.

### 2.3. Ví dụ phân cấp tổ chức

**Tập đoàn → Pháp nhân → Đơn vị kinh doanh → Chi nhánh → Bộ phận.**

Không phải mọi tổ chức có cùng cấu trúc. Nếu chi nhánh thuộc một pháp nhân và có kho riêng, mô hình cần giữ quan hệ đúng để người dùng không cộng một đơn vị hai lần hoặc drill-down vào nhánh không thuộc phạm vi.

### 2.4. Ví dụ phân cấp hàng hóa

**Danh mục hàng → Nhóm hàng → Dòng sản phẩm → SKU → Lô/serial.**

Ở mức nhóm hàng, người dùng xem tổng doanh thu hoặc tồn kho; ở mức SKU, xem mã hàng cụ thể; ở mức lô/serial, điều tra nguồn gốc, hạn dùng hoặc lịch sử di chuyển. Không phải mọi measure đều có ý nghĩa ở mọi cấp: giá trị tồn có thể xem theo lô, còn biên lợi nhuận theo serial có thể không có ý nghĩa nếu không có giá vốn ở grain đó.

## 3. Thiết kế chỉ tiêu để tổng và chi tiết khớp nhau

### 3.1. Định nghĩa measure trước khi tạo báo cáo

Mỗi chỉ tiêu cần có:

- Tên nghiệp vụ và định nghĩa.
- Công thức và đơn vị.
- Grain nguồn.
- Các trạng thái được tính hoặc loại trừ.
- Ngày dùng để phân kỳ.
- Tiền tệ và quy tắc quy đổi.
- Quy tắc làm tròn.
- Nguồn chuẩn và owner.
- Cách tổng hợp ở các cấp.

Ví dụ “doanh thu” có thể là tổng giá trị hóa đơn đã ghi sổ, doanh thu thuần sau giảm trừ, hay doanh thu theo ngày giao hàng. Nếu các báo cáo dùng các định nghĩa khác nhau nhưng cùng nhãn “Doanh thu”, người dùng sẽ thấy số liệu không khớp dù mỗi truy vấn đều chạy đúng theo logic riêng.

### 3.2. Measure cộng được, cộng một phần và không cộng được

| Loại | Đặc điểm | Ví dụ | Lưu ý khi drill-down |
|---|---|---|---|
| **Additive** | Có thể cộng theo mọi chiều phù hợp | Số lượng bán, giá trị dòng hóa đơn | Tổng chi tiết phải bằng tổng cấp trên trong cùng filter context |
| **Semi-additive** | Chỉ cộng theo một số chiều, không cộng theo chiều khác | Số dư tồn kho tại thời điểm, số dư ngân hàng | Không cộng số dư cuối ngày của nhiều ngày để ra số dư tháng |
| **Non-additive** | Không thể cộng trực tiếp | Tỷ lệ chuyển đổi, biên lợi nhuận %, giá trung bình | Tính lại từ tử số/mẫu số ở cấp đang xem |

Ví dụ biên lợi nhuận:

\[
\text{Biên lợi nhuận} = \frac{\text{Doanh thu thuần} - \text{Giá vốn}}{\text{Doanh thu thuần}}
\]

Không cộng tỷ lệ biên lợi nhuận của các chi nhánh để ra tỷ lệ toàn công ty. Phải cộng doanh thu và giá vốn rồi tính lại tỷ lệ ở cấp tổng hợp.

### 3.3. Ví dụ tổng doanh thu theo vùng

Giả sử báo cáo doanh thu thuần quý 2/2026 của pháp nhân TM01 có số liệu:

| Vùng | Doanh thu thuần |
|---|---:|
| Miền Bắc | 4.800.000.000 VND |
| Miền Nam | 4.200.000.000 VND |
| Miền Trung | 3.000.000.000 VND |
| **Tổng** | **12.000.000.000 VND** |

Kiểm tra:

\[
4{,}8 + 4{,}2 + 3{,}0 = 12{,}0 \text{ tỷ VND}
\]

Khi người dùng drill-down vào miền Bắc, hệ thống mở các chi nhánh thuộc miền Bắc và giữ nguyên bộ lọc pháp nhân TM01, quý 2/2026, trạng thái hóa đơn và tiền tệ. Tổng các chi nhánh thuộc miền Bắc phải bằng 4,8 tỷ trong cùng ngữ cảnh. Nếu một hóa đơn thuộc hai vùng do mapping địa điểm sai, cần xử lý dimension mapping trước khi kết luận báo cáo sai.

### 3.4. Xử lý chiết khấu, thuế, phí và tiền tệ

Để tổng và chi tiết khớp:

- Xác định measure đang là trước thuế hay sau thuế.
- Quy định cách trừ chiết khấu, hàng trả lại và credit note.
- Phân biệt phí vận chuyển, phụ thu và khoản thu hộ.
- Xác định tiền tệ giao dịch, tiền tệ hạch toán và tiền tệ báo cáo.
- Chốt tỷ giá, ngày tỷ giá và phương pháp quy đổi.
- Quy định làm tròn ở cấp dòng hay cấp chứng từ.
- Không cộng trực tiếp các giá trị khác tiền tệ.

Nếu báo cáo tổng hợp theo VND, mỗi dòng nguồn ngoại tệ phải có quy tắc quy đổi được phê duyệt. Tổng của các dòng sau quy đổi có thể chênh nhỏ với tổng quy đổi ở cấp chứng từ nếu cách làm tròn khác nhau; cần thống nhất cách tính để drill-through giải thích được sai khác.

## 4. Từ KPI xuống dimension, giao dịch và chứng từ

### 4.1. Đường truy vết doanh thu

Một đường truy vết minh họa:

**Doanh thu thuần toàn công ty**

→ Pháp nhân TM01

→ Quý 2/2026

→ Vùng miền Bắc

→ Chi nhánh Hà Nội

→ Khách hàng KH-001

→ Hóa đơn INV-001

→ Dòng hóa đơn 10

→ SO-001

→ Delivery DN-001

→ Chứng từ ghi sổ GL-001.

Mỗi bước phải giữ khóa liên kết và ngữ cảnh filter. Nếu người dùng mở invoice, họ cần thấy trạng thái, ngày chứng từ, ngày ghi sổ, tiền tệ, số tiền, dòng hàng và tham chiếu SO/delivery liên quan.

### 4.2. Một measure có thể có nhiều nguồn chi tiết

Doanh thu báo cáo có thể lấy từ:

- Hóa đơn bán đã ghi sổ.
- Credit note/return invoice để giảm doanh thu.
- Bút toán điều chỉnh doanh thu theo chính sách.
- Hệ thống billing bên ngoài được tích hợp vào ERP.

Không giả định mỗi KPI chỉ có một loại chứng từ. Định nghĩa measure phải liệt kê loại nguồn nào được tính, dấu cộng/trừ và quan hệ loại trừ để tránh đếm trùng một giao dịch xuất hiện ở cả ERP và hệ thống nguồn.

### 4.3. Đường truy vết tồn kho

**Giá trị tồn theo pháp nhân/kho**

→ Kho K01

→ Nhóm hàng nguyên vật liệu

→ SKU M1

→ Lô LOT-01

→ Phiếu nhập GR-001 / Phiếu xuất GI-001 / Điều chỉnh ADJ-001

→ Dòng chứng từ nguồn và bút toán tồn kho liên quan.

Tồn kho là measure semi-additive theo thời gian. Báo cáo số dư cuối ngày cần chọn snapshot hoặc tính số dư đến thời điểm chốt; không cộng số dư từng ngày để ra tồn tháng.

### 4.4. Đường truy vết công nợ

**Số dư phải trả theo nhà cung cấp**

→ Pháp nhân TM01

→ Nhà cung cấp NCC-08

→ Hóa đơn IV-81

→ PO-08 / GR-81

→ Bút toán AP và các khoản thanh toán/điều chỉnh.

Số dư công nợ có thể bao gồm hóa đơn, thanh toán chưa phân bổ, credit note, ứng trước và điều chỉnh. Drill-through phải cho biết thành phần nào làm tăng/giảm số dư và trạng thái tất toán của từng chứng từ.

## 5. Mô hình dữ liệu và data lineage

### 5.1. Mô hình fact và dimension

Trong kho dữ liệu hoặc lớp báo cáo, mô hình dạng sao (star schema) thường giúp xác định rõ:

- **Fact table:** chứa số đo ở grain cụ thể, ví dụ từng dòng hóa đơn, từng dòng giao hàng hoặc từng lần biến động tồn.
- **Dimension table:** chứa mô tả và phân cấp như thời gian, khách hàng, sản phẩm, pháp nhân, kho và tài khoản.
- **Bridge/cross-reference:** xử lý quan hệ nhiều-nhiều hoặc mapping giữa mã nguồn và mã ERP.

Ví dụ fact doanh thu có grain “một dòng hóa đơn đã ghi sổ”; dimension khách hàng, sản phẩm, thời gian và pháp nhân cung cấp chiều phân tích. Khóa hóa đơn và dòng hóa đơn phải được giữ để drill-through về ERP.

Không trộn nhiều grain trong một fact mà không có quy tắc. Nếu một bảng có một dòng cho mỗi hóa đơn và một dòng cho mỗi lần thanh toán, join trực tiếp có thể nhân số tiền hóa đơn theo số lần thanh toán.

### 5.2. Data lineage là gì?

**Data lineage** mô tả dữ liệu đi từ đâu, qua biến đổi nào và được sử dụng ở đâu. Với một chỉ tiêu báo cáo, lineage nên chỉ ra:

1. Hệ thống nguồn và bảng/chủ thể nghiệp vụ.
2. Trường nguồn và khóa định danh.
3. Quy tắc lọc trạng thái, ngày và phạm vi.
4. Mapping mã, đơn vị và tiền tệ.
5. Biến đổi, phép tính, phân bổ và quy tắc loại trừ.
6. Kho dữ liệu/fact/dimension hoặc semantic layer.
7. Báo cáo/KPI sử dụng dữ liệu.
8. Khóa để quay về chứng từ gốc.

Lineage không chỉ là tên bảng kỹ thuật. Người dùng và kiểm toán cần hiểu tại sao một dòng được tính vào KPI và có thể mở bằng chứng nguồn.

### 5.3. Khóa liên kết bắt buộc

Để drill-through ổn định, cần lưu các khóa phù hợp:

- Source system ID.
- Company/legal entity ID.
- Business document type.
- Document number và line number.
- ERP internal ID.
- External reference number.
- Posting/document date.
- Migration/integration batch ID nếu có.
- Version hoặc trạng thái hiệu lực.

Không dùng riêng tên khách hàng, mô tả hàng hóa hoặc số tiền để nối dữ liệu. Những thuộc tính đó có thể trùng hoặc thay đổi. Khi số chứng từ nguồn và ERP khác nhau, dùng bảng cross-reference có phạm vi và ngày hiệu lực.

### 5.4. Xử lý thay đổi lịch sử (slowly changing dimensions)

Một khách hàng có thể đổi vùng, một sản phẩm có thể đổi nhóm hoặc một chi nhánh chuyển pháp nhân. Báo cáo cần quyết định:

- Dùng thuộc tính hiện tại cho toàn bộ lịch sử (current view).
- Giữ thuộc tính tại thời điểm giao dịch (historical/as-was view).
- Hiển thị cả hai khi cần so sánh.

Ví dụ khách hàng KH-001 chuyển từ miền Bắc sang miền Nam vào ngày 01/07. Doanh thu tháng 6 có thể cần tiếp tục được phân tích theo miền Bắc tại thời điểm phát sinh, dù hồ sơ khách hàng hiện tại thuộc miền Nam. Nếu dimension chỉ ghi đè giá trị mới, báo cáo lịch sử có thể thay đổi mà không có giao dịch nào thay đổi.

## 6. Bộ lọc và ngữ cảnh phải được giữ khi drill-down

### 6.1. Filter context

Khi người dùng đang xem một ô dữ liệu, hệ thống phải giữ các điều kiện tạo ra ô đó:

- Kỳ thời gian và loại ngày.
- Pháp nhân/đơn vị/chi nhánh.
- Tiền tệ và tỷ giá báo cáo.
- Trạng thái chứng từ.
- Nhóm hàng, khách hàng, nhà cung cấp hoặc tài khoản.
- Bộ lọc người dùng đặt thêm.
- Bộ lọc quyền dữ liệu tự động áp dụng.

Khi drill-down từ doanh thu quý 2 của TM01 vào miền Bắc, hệ thống không được bỏ bộ lọc quý hoặc đổi tiền tệ. Có thể thêm điều kiện chi nhánh/khách hàng, nhưng không được mở rộng phạm vi dữ liệu ngoài ngữ cảnh ban đầu.

### 6.2. Breadcrumb và khả năng quay lại

Giao diện nên cho biết đường đi hiện tại, ví dụ:

**Doanh thu > 2026 > Q2 > TM01 > Miền Bắc > Hà Nội > KH-001 > INV-001**

Người dùng cần:

- Nhìn thấy cấp hiện tại và các bộ lọc đang áp dụng.
- Quay lại cấp cha mà không mất bộ lọc.
- Mở chứng từ nguồn trong quyền cho phép.
- Sao chép/liên kết báo cáo có ngữ cảnh nếu chính sách chia sẻ cho phép.
- Biết khi nào đã chuyển từ dữ liệu tổng hợp sang hệ thống giao dịch.

### 6.3. Bộ lọc tương tác không được thay thế quyền

Người dùng có thể bỏ hoặc thay đổi filter trên báo cáo, nhưng không thể xóa row-level security hoặc field-level security. Ví dụ, trưởng kho K01 không được xem K02 bằng cách sửa URL, gọi API hoặc chọn bộ lọc khác. Quyền phải được kiểm tra ở backend và lớp truy vấn, không chỉ ở giao diện.

### 6.4. Trạng thái và loại ngày

Một báo cáo có thể lọc:

- Ngày chứng từ.
- Ngày giao/nhận.
- Ngày hóa đơn.
- Ngày ghi sổ.
- Ngày thanh toán.

Các ngày này trả lời câu hỏi khác nhau. Ví dụ, doanh thu theo ngày ghi sổ có thể thuộc tháng 7 dù hóa đơn mang ngày 30/06. Khi drill-through, hiển thị rõ trường ngày nào đang quyết định phân kỳ.

## 7. Quyền truy cập khi drill-down và drill-through

### 7.1. Kế thừa quyền từ báo cáo đến chứng từ

Người dùng có quyền xem KPI tổng hợp không mặc nhiên được xem mọi chứng từ chi tiết. Cần phân biệt:

- Quyền xem số tổng hợp.
- Quyền xem dimension chi tiết.
- Quyền mở danh sách giao dịch.
- Quyền mở chứng từ gốc.
- Quyền xem trường nhạy cảm trên chứng từ.
- Quyền tải/xuất chi tiết.

Ví dụ giám đốc vùng được xem doanh thu tổng hợp của vùng; quyền drill-through tới tên khách hàng, chiết khấu hoặc thông tin hợp đồng có thể cần thêm quyền.

### 7.2. Row-level và field-level security

- **Row-level security:** chỉ trả các bản ghi thuộc phạm vi người dùng được phép.
- **Field-level security:** ẩn hoặc che trường nhạy cảm như giá vốn, hạn mức, tài khoản ngân hàng, lương.
- **Object permission:** kiểm soát người dùng được mở loại chứng từ nào.
- **Export permission:** kiểm soát khả năng tải danh sách hoặc chứng từ.

Các lớp quyền phải áp dụng đồng nhất trên dashboard, drill-down, drill-through, API, file xuất, cache và liên kết chia sẻ.

### 7.3. Rủi ro suy luận từ số tổng hợp

Một báo cáo tổng hợp có thể tiết lộ thông tin nhạy cảm khi nhóm chỉ có một hoặc hai bản ghi. Ví dụ báo cáo chi phí nhân sự của một phòng ban chỉ có một nhân viên có thể làm lộ mức lương dù không hiển thị tên. Có thể cần:

- Ngưỡng số lượng bản ghi tối thiểu trước khi hiển thị nhóm.
- Ẩn hoặc gộp nhóm quá nhỏ.
- Giới hạn drill-down theo vai trò.
- Che trường và giới hạn export.
- Ghi log các lần truy vấn nhạy cảm.

Không coi dữ liệu tổng hợp luôn vô hại; đánh giá khả năng suy luận kết hợp nhiều bộ lọc.

## 8. Độ mới dữ liệu, snapshot và xử lý dữ liệu đến muộn

### 8.1. As-of và freshness

Mỗi báo cáo cần hiển thị:

- Thời điểm dữ liệu được cập nhật gần nhất.
- Mốc dữ liệu có hiệu lực (as-of).
- Kỳ báo cáo.
- Nguồn dữ liệu đã hoàn tất đồng bộ hay còn pending.
- Trạng thái refresh và lỗi gần nhất nếu có.

“Cập nhật lúc 10:00” khác với “số liệu đến 10:00”. Một báo cáo refresh lúc 10:00 có thể chỉ chứa giao dịch ghi sổ đến 09:45. Cần hiển thị rõ watermark hoặc thời điểm chốt nguồn.

### 8.2. Dữ liệu đến muộn và điều chỉnh

Ví dụ hóa đơn có ngày chứng từ 30/06 nhưng được đồng bộ vào kho dữ liệu ngày 02/07:

- Báo cáo theo ngày chứng từ có thể cập nhật lại tháng 6.
- Báo cáo snapshot đã khóa có thể giữ nguyên và ghi nhận điều chỉnh ở kỳ sau.
- Báo cáo theo ngày ghi sổ có thể đưa giao dịch vào tháng 7.

Chính sách phải quy định kỳ nào được phép mở lại, ai duyệt điều chỉnh, cách hiển thị restatement và cách lưu phiên bản báo cáo đã phát hành.

### 8.3. Snapshot và tái lập báo cáo

Với báo cáo quản trị hoặc tài chính đã phát hành, cần khả năng tái lập:

- Lưu thời điểm chạy và watermark.
- Lưu phiên bản công thức/semantic model.
- Lưu filter context, kỳ và tiền tệ.
- Ghi nhận các bản ghi đến muộn hoặc bị điều chỉnh.
- Giữ snapshot hoặc version kết quả theo chính sách.

Nếu cùng một kỳ nhưng số liệu thay đổi, người dùng phải biết thay đổi do giao dịch mới, điều chỉnh, mapping dimension hay thay đổi công thức.

## 9. Đối soát tổng hợp với chi tiết và nguồn

### 9.1. Các lớp đối soát

| Lớp | Câu hỏi kiểm tra | Bằng chứng |
|---|---|---|
| KPI tổng hợp | Measure được tính đúng theo định nghĩa? | Công thức, filter và kết quả |
| Dimension | Tổng các nhánh con có khớp nhánh cha? | Báo cáo theo vùng/chi nhánh/nhóm |
| Fact/detail | Các dòng giao dịch có tạo nên tổng? | Danh sách dòng hóa đơn/giao dịch |
| Chứng từ ERP | Dòng báo cáo có liên kết đúng chứng từ? | Mã chứng từ, dòng, trạng thái và ngày |
| Hệ thống nguồn | Có thiếu/trùng giao dịch khi tích hợp? | Manifest, log, source ID và batch |
| Sổ cái/đối soát | Chỉ tiêu tài chính có khớp sổ theo định nghĩa? | Trial balance, subledger và reconciliation |

### 9.2. Tổng chi tiết phải khớp tổng cha trong cùng ngữ cảnh

Nếu báo cáo tổng doanh thu là 12 tỷ VND và ba vùng lần lượt 4,8; 4,2; 3,0 tỷ VND, tổng vùng phải bằng 12 tỷ. Khi drill-down miền Bắc 4,8 tỷ, tổng các chi nhánh miền Bắc phải bằng 4,8 tỷ.

Nếu không khớp, kiểm tra:

- Filter context có bị mất hoặc thêm điều kiện không?
- Bản ghi có bị join nhân bản không?
- Có giao dịch chưa được phân vùng hoặc dimension key bị null không?
- Có trạng thái/loại chứng từ bị loại ở cấp này nhưng được tính ở cấp khác không?
- Tiền tệ/tỷ giá/làm tròn có khác nhau không?
- Có dữ liệu đến muộn hoặc snapshot khác thời điểm không?

### 9.3. Đối soát báo cáo với sổ cái

Không phải mọi KPI vận hành phải khớp trực tiếp GL. Ví dụ doanh thu theo đơn hàng có thể tính theo ngày giao, trong khi doanh thu kế toán theo ngày ghi sổ. Trước khi đối soát, xác định:

- Cùng kỳ và cùng loại ngày chưa?
- Cùng pháp nhân, tiền tệ và tài khoản chưa?
- Có loại trừ hóa đơn nháp, credit note, nội bộ hoặc giao dịch chưa ghi sổ không?
- Có khoản dồn tích, điều chỉnh, phân bổ hoặc bút toán tổng hợp không?
- Measure là doanh thu vận hành hay doanh thu kế toán?

Nếu khác nhau theo định nghĩa, báo cáo phải giải thích bridge/reconciliation giữa hai con số, không ép một chỉ tiêu vận hành bằng GL bằng mọi giá.

### 9.4. Xử lý bản ghi không có dimension hoặc nguồn

Không âm thầm loại bỏ bản ghi vì thiếu mã khách hàng, kho hoặc sản phẩm. Cần:

- Ghi vào nhóm “Unknown/Unmapped” nếu chính sách cho phép.
- Hiển thị số lượng và giá trị chưa mapping.
- Tạo exception có owner và thời hạn.
- Ngăn drill-through giả tới chứng từ không tồn tại.
- Khi mapping được sửa, tái xử lý và lưu lịch sử.

Một tổng báo cáo không thể giải thích đầy đủ nếu một phần giá trị nằm trong nhóm chưa xác định mà người dùng không nhìn thấy.

## 10. Hiệu năng và trải nghiệm drill-down

### 10.1. Tối ưu theo grain và đường truy vấn

Drill-down có thể truy vấn lượng dữ liệu lớn. Cần:

- Xác định grain và khóa lọc phổ biến.
- Tạo index/partition theo thời gian, pháp nhân, chứng từ hoặc dimension quan trọng.
- Dùng aggregate table/materialized view cho cấp tổng hợp phù hợp.
- Giữ khóa để truy ngược từ aggregate về fact.
- Phân trang danh sách giao dịch; tránh tải tất cả bản ghi một lần.
- Chỉ truy vấn chi tiết khi người dùng thực sự mở drill-through.
- Có giới hạn khoảng thời gian/số dòng cho export.

Không dùng cache tổng hợp theo cách bỏ qua quyền người dùng. Cache cần phân biệt phạm vi quyền hoặc chỉ lưu dữ liệu đã được phép chia sẻ.

### 10.2. Tải theo nhu cầu và phản hồi

Giao diện nên:

- Hiển thị trạng thái đang tải và thời điểm dữ liệu.
- Giữ filter/breadcrumb trong khi chuyển cấp.
- Phân trang hoặc tìm kiếm khi danh sách lớn.
- Cho biết số bản ghi và tổng giá trị của trang/tập dữ liệu.
- Báo rõ khi dữ liệu chi tiết không có hoặc quyền không cho phép.
- Tránh hiển thị “0” khi truy vấn lỗi hoặc chưa tải xong.

### 10.3. Ngưỡng hiệu năng phải được thỏa thuận

Yêu cầu báo cáo nên đặt mục tiêu theo cấp:

- Thời gian tải dashboard tổng hợp.
- Thời gian drill-down sang cấp dimension.
- Thời gian drill-through sang danh sách chứng từ.
- Thời gian mở chi tiết chứng từ.
- Số dòng trả về và thời gian export.
- Số người dùng đồng thời và thời gian làm mới dữ liệu.

Đặt ngưỡng theo khối lượng và hạ tầng thực tế; không hứa mọi truy vấn chi tiết đều phản hồi tức thời nếu có hàng triệu dòng.

## 11. Đặc tả yêu cầu báo cáo có drill-down

### 11.1. Mẫu yêu cầu

| Trường | Nội dung cần ghi |
|---|---|
| Report ID / tên | Mã và tên báo cáo |
| Mục đích | Quyết định hoặc quy trình mà báo cáo hỗ trợ |
| Người dùng | Vai trò, phòng ban, pháp nhân |
| KPI/measure | Định nghĩa, công thức, đơn vị và grain |
| Dimension/hierarchy | Các chiều và cấp drill-down |
| Bộ lọc mặc định | Kỳ, pháp nhân, trạng thái, tiền tệ |
| Drill-through target | Danh sách giao dịch/chứng từ đích |
| Source/lineage | Hệ thống, bảng, trường, mapping và khóa nguồn |
| Refresh/as-of | Lịch refresh, watermark và độ trễ cho phép |
| Quyền | Row-level, field-level, report, export và share |
| Đối soát | Tổng cha/con, detail/fact, ERP, GL và nguồn |
| Hiệu năng | Thời gian phản hồi, concurrency, giới hạn dòng |
| Audit | Lịch sử xem, xuất và thay đổi định nghĩa |
| Owner/approver | Người sở hữu KPI và người phê duyệt thay đổi |

### 11.2. Ví dụ yêu cầu báo cáo doanh thu

**Report ID:** RPT-SALES-01  
**Mục đích:** Theo dõi doanh thu thuần theo pháp nhân, vùng, chi nhánh, khách hàng và chứng từ.  
**Người dùng:** Giám đốc kinh doanh, quản lý vùng, kế toán doanh thu theo phạm vi.  
**Measure:** Doanh thu thuần từ hóa đơn bán đã ghi sổ trừ credit note/return theo định nghĩa đã duyệt; tiền tệ báo cáo VND.  
**Grain:** Dòng hóa đơn/điều chỉnh đã ghi sổ.  
**Hierarchy:** Tập đoàn → pháp nhân → vùng → chi nhánh → khách hàng → hóa đơn → dòng hóa đơn.  
**Filter mặc định:** Kỳ ghi sổ, pháp nhân, trạng thái Posted.  
**Drill-through:** Hóa đơn → SO → delivery → chứng từ GL liên quan.  
**Nguồn:** ERP AR/Sales và bảng mapping mã nguồn/ERP.  
**Freshness:** Theo lịch đồng bộ được phê duyệt; hiển thị watermark.  
**Quyền:** Người dùng chỉ xem pháp nhân/vùng được giao; giá vốn và trường nhạy cảm có quyền riêng.  
**Đối soát:** Tổng vùng bằng tổng pháp nhân; tổng dòng hóa đơn bằng measure theo cùng filter; bridge với GL khi khác ngày ghi nhận.  
**Audit:** Ghi nhận export, chia sẻ và truy cập drill-through theo chính sách.

### 11.3. Quy trình thiết kế và phê duyệt

1. Phỏng vấn người dùng và xác định câu hỏi quản trị.
2. Chuẩn hóa glossary/KPI và xác định owner.
3. Chọn grain, measure, dimension và hierarchy.
4. Vẽ đường truy vết từ KPI tới chứng từ và nguồn.
5. Xác định filter context, ngày, tiền tệ, trạng thái và refresh.
6. Thiết kế quyền báo cáo, drill-through, export và chia sẻ.
7. Xác định đối soát và ngưỡng chấp nhận.
8. Prototype, kiểm thử với người dùng và dữ liệu thật đã được phép.
9. Owner nghiệp vụ, Finance, Data/IT và Security phê duyệt.
10. Bàn giao định nghĩa, lineage, test evidence và quy trình thay đổi.

## 12. Bộ kiểm thử và tiêu chí nghiệm thu

### 12.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **DR-01** | Tổng doanh thu theo pháp nhân | Measure khớp công thức và nguồn đã duyệt |
| **DR-02** | Drill-down năm → quý → tháng | Giữ đúng kỳ và tổng các tháng khớp quý |
| **DR-03** | Drill-down tập đoàn → pháp nhân → vùng | Không trùng hoặc bỏ sót đơn vị |
| **DR-04** | Drill-through KPI tới invoice | Danh sách chứng từ tạo nên số tổng |
| **DR-05** | Mở invoice từ báo cáo | Đúng chứng từ, dòng, ngày, trạng thái và số tiền |
| **DR-06** | Drill-through invoice tới SO/delivery | Giữ đúng liên kết nguồn |
| **DR-07** | Thay đổi filter trong lúc drill-down | Giữ filter context hoặc cập nhật rõ ràng |
| **DR-08** | Người dùng thay URL/bộ lọc sang pháp nhân khác | Không trả dữ liệu ngoài quyền |
| **DR-09** | Người không có quyền xem giá vốn mở drill-through | Trường nhạy cảm bị che/từ chối |
| **DR-10** | Export từ cấp chi tiết | Chỉ xuất dữ liệu và trường được phép |
| **DR-11** | Dữ liệu đến muộn sau refresh | Watermark và kỳ được cập nhật/ghi chú đúng |
| **DR-12** | Dimension key không mapping | Hiển thị Unknown/exception, không âm thầm bỏ giá trị |
| **DR-13** | Credit note/return | Measure giảm đúng theo định nghĩa |
| **DR-14** | Join một invoice với nhiều payment | Không nhân đôi giá trị invoice |
| **DR-15** | Measure semi-additive là tồn cuối ngày | Không cộng số dư nhiều ngày thành số dư tháng |
| **DR-16** | Tỷ lệ biên lợi nhuận ở cấp tổng | Tính lại từ doanh thu và giá vốn, không cộng phần trăm |
| **DR-17** | Báo cáo đã phát hành được tái lập | Cùng snapshot/version/filter cho ra cùng kết quả |
| **DR-18** | Người dùng mở dashboard được chia sẻ | Quyền của người mở được áp dụng, không kế thừa quyền chủ báo cáo |
| **DR-19** | Danh sách chi tiết có hàng triệu dòng | Phân trang/giới hạn và thời gian phản hồi đạt mục tiêu |
| **DR-20** | Tổng báo cáo đối chiếu với GL | Khớp theo định nghĩa hoặc có bridge giải thích chênh lệch |

### 12.2. Tiêu chí nghiệm thu

Báo cáo có drill-down có thể được nghiệm thu khi:

- KPI, công thức, grain, trạng thái và ngày phân kỳ được owner phê duyệt.
- Hierarchy và đường drill-through tới chứng từ được mô tả, hoạt động đúng.
- Tổng cha/con và tổng chi tiết khớp trong cùng filter context hoặc sai khác được giải thích.
- Mỗi bản ghi chi tiết có khóa truy vết tới chứng từ và nguồn phù hợp.
- Dữ liệu đến muộn, điều chỉnh và snapshot có thể nhận diện.
- Quyền dữ liệu/trường được kế thừa ở mọi cấp, kể cả API và export.
- Không có lỗi nhân bản do join sai grain hoặc quan hệ nhiều-nhiều.
- Measure semi-additive/non-additive được tổng hợp đúng.
- Hiệu năng đạt mục tiêu đã thỏa thuận với khối lượng kiểm thử đại diện.
- Có tài liệu lineage, owner, audit và quy trình thay đổi.

### 12.3. Bằng chứng bàn giao

- Định nghĩa KPI và glossary.
- Data model/grain, measure, dimension và hierarchy.
- Sơ đồ lineage và mapping khóa nguồn–đích.
- Mẫu báo cáo và bộ filter context.
- Ma trận quyền drill-down/drill-through/export.
- Báo cáo đối soát tổng–chi tiết–ERP/GL.
- Kết quả test, defect và ngoại lệ còn mở.
- Mục tiêu refresh/freshness và hiệu năng.
- Owner, approver và quy trình quản trị thay đổi.

## 13. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ thiết kế KPI tổng hợp | Không thể điều tra nguyên nhân | Xác định đường drill-down/drill-through từ đầu |
| Không xác định grain | Join nhân bản hoặc tổng sai | Chốt grain cho từng fact và measure |
| Dùng cùng nhãn cho các định nghĩa khác nhau | Báo cáo không khớp | Glossary, công thức và owner thống nhất |
| Mất filter context khi drill | Tổng chi tiết không khớp số cha | Giữ kỳ, pháp nhân, tiền tệ, trạng thái và quyền |
| Dùng tên hoặc số tiền làm khóa nối | Drill-through nhầm chứng từ | Dùng document ID/line ID và cross-reference |
| Cộng tỷ lệ hoặc số dư theo thời gian | KPI tổng hợp sai | Phân loại additive/semi-additive/non-additive |
| Không tính credit note/return | Doanh thu bị thổi phồng | Định nghĩa dấu và loại chứng từ |
| Không kiểm soát quyền ở cấp chi tiết | Lộ dữ liệu qua drill-through/export | Row-level, field-level và export permission |
| Chỉ đối chiếu với GL mà không hiểu định nghĩa | Kết luận sai khi ngày vận hành khác ngày ghi sổ | Có bridge/reconciliation theo measure |
| Không hiển thị freshness | Người dùng hiểu nhầm dữ liệu mới nhất | Watermark, as-of và trạng thái refresh |
| Cache tổng hợp không phân biệt quyền | Rò rỉ dữ liệu giữa người dùng | Cache theo security context hoặc dữ liệu chia sẻ được duyệt |
| Drill-through tải toàn bộ dữ liệu | Chậm và quá tải | Phân trang, giới hạn và tải theo nhu cầu |

## 14. Bài tập thực hành và tự đối chiếu

### Bài 1 — Thiết kế đường drill-down doanh thu

Báo cáo quý 2/2026 của TM01 có doanh thu thuần 12 tỷ VND: miền Bắc 4,8 tỷ, miền Nam 4,2 tỷ, miền Trung 3 tỷ. Người dùng chọn miền Bắc và muốn tìm hóa đơn tạo nên số 4,8 tỷ.

**Yêu cầu:** Đề xuất các cấp drill-down/drill-through và các điều kiện phải giữ.

**Tự đối chiếu:** Tập đoàn/pháp nhân TM01 → quý 2/2026 → miền Bắc → chi nhánh → khách hàng → hóa đơn → dòng hóa đơn → SO/delivery/GL liên quan. Giữ nguyên kỳ, pháp nhân, trạng thái, tiền tệ và quyền người dùng. Tổng chi nhánh phải bằng 4,8 tỷ trong cùng filter context.

### Bài 2 — Tìm nguyên nhân tổng chi tiết không khớp

Báo cáo doanh thu vùng miền Bắc hiển thị 4,8 tỷ. Danh sách invoice drill-through cộng lại 4,95 tỷ.

**Yêu cầu:** Nêu ít nhất năm kiểm tra trước khi kết luận KPI sai.

**Tự đối chiếu:** Kiểm tra filter context, ngày ghi sổ/ngày hóa đơn, trạng thái Posted, credit note/return, pháp nhân/chi nhánh mapping, tiền tệ/tỷ giá/làm tròn, invoice bị join lặp do nhiều payment/delivery, dữ liệu đến muộn và snapshot. Kiểm tra các dòng Unknown/Unmapped và quy tắc loại trừ.

### Bài 3 — Chọn cách tổng hợp measure

Một dashboard hiển thị tồn cuối ngày theo kho và biên lợi nhuận theo vùng. Người dùng muốn cộng tồn cuối ngày của tất cả ngày trong tháng và lấy trung bình đơn giản các tỷ lệ biên lợi nhuận của các vùng.

**Yêu cầu:** Đánh giá hai cách tính.

**Tự đối chiếu:** Tồn cuối ngày là semi-additive theo thời gian; cần lấy snapshot tại thời điểm chốt hoặc tính số dư tại ngày cuối kỳ, không cộng số dư từng ngày. Biên lợi nhuận là non-additive; tính lại từ tổng doanh thu thuần và tổng giá vốn của phạm vi, không lấy trung bình đơn giản các tỷ lệ nếu không có trọng số phù hợp.

### Bài 4 — Bảo mật drill-through

Giám đốc vùng xem được doanh thu tổng hợp. Họ mở drill-through tới invoice và thấy giá vốn, biên lợi nhuận, thông tin hợp đồng ngoài phạm vi.

**Yêu cầu:** Nêu các lớp quyền cần kiểm tra.

**Tự đối chiếu:** Kiểm tra quyền report, row-level theo vùng/pháp nhân, object permission trên invoice, field-level cho giá vốn/hợp đồng, quyền export/API, cache và liên kết chia sẻ. Quyền xem KPI không tự động cấp quyền xem mọi trường chứng từ.

### Bài 5 — Dữ liệu đến muộn và snapshot

Hóa đơn có ngày chứng từ 30/06 nhưng được đồng bộ vào kho dữ liệu ngày 02/07. Báo cáo theo ngày ghi sổ và báo cáo theo ngày chứng từ hiển thị khác nhau.

**Yêu cầu:** Giải thích vì sao có khác biệt và thông tin nào phải hiển thị.

**Tự đối chiếu:** Hai báo cáo dùng hai loại ngày khác nhau; ngày chứng từ có thể đưa vào tháng 6, ngày ghi sổ có thể thuộc tháng 7. Cần hiển thị ngày phân kỳ, as-of, watermark, thời điểm refresh, trạng thái đồng bộ và chính sách mở lại kỳ/restatement.

## Ghi nhớ

Drill-down đưa người dùng từ tổng hợp xuống cấp dimension chi tiết; drill-through mở giao dịch và chứng từ tạo nên số liệu. Đường truy vết phải được thiết kế từ KPI, grain, measure và hierarchy đến khóa chứng từ và hệ thống nguồn. Tổng cha/con chỉ so sánh được khi cùng công thức, filter context, ngày, trạng thái và tiền tệ. Cần phân loại measure additive, semi-additive và non-additive; giữ lineage, as-of, watermark và phiên bản snapshot. Quyền dữ liệu/trường phải được áp dụng ở mọi cấp, kể cả drill-through, API và export. **Một báo cáo tốt không chỉ cho biết con số mà còn giải thích được con số đến từ giao dịch nào, theo quy tắc nào và có bằng chứng ở đâu.**
