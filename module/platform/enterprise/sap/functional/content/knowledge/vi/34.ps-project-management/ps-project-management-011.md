# Chọn đối tượng nhận quyết toán theo loại dự án và kiểm tra quy tắc phân bổ chi phí

## Mục tiêu và phạm vi

Trong SAP PS, một WBS có thể tập hợp đúng chi phí nhưng vẫn cho kết quả quản trị sai nếu quyết toán sang nhầm đối tượng nhận. Bài học này thuộc SAP Functional, tập trung vào quyết định nghiệp vụ, cấu hình liên quan và bằng chứng đối chiếu giữa PS, CO và FI, không chỉ vào việc chạy thành công một chức năng.

Sau bài học, bạn có thể:

- Giải thích vì sao một dự án chi phí nội bộ, dự án đầu tư và dự án khách hàng không mặc nhiên dùng cùng đối tượng nhận.
- Phân biệt settlement profile, settlement rule, allocation structure và source structure.
- Kiểm tra tỷ lệ, kỳ hiệu lực, phạm vi khoản mục chi phí và đường đi qua các WBS.
- Đối chiếu chi phí nguồn, bút toán quyết toán và số nhận; phân biệt số dư ròng bằng không với lịch sử chi phí bị xóa.
- Thực hiện bài thử độc lập của DV-07: chuyển 100% của 5,1 triệu đồng từ bản sao WBS-20 sang CC-20, không làm sai kết quả dự án dịch vụ gốc.

**Phạm vi sản phẩm:** các khái niệm chính dùng cho SAP PS và cơ chế quyết toán cổ điển trong SAP ERP hoặc SAP S/4HANA có phạm vi tương ứng. Giao diện, mã cấu hình, loại dự án, cơ chế ghi nhận doanh thu và ứng dụng chạy quyết toán phụ thuộc phiên bản, mô hình triển khai và phạm vi đã kích hoạt. Không coi hướng dẫn cho dự án đầu tư trong Public Edition là đường dẫn thao tác chung cho mọi hệ thống.

Các bước dưới đây là thiết kế bài thực hành trong môi trường học tập. Không yêu cầu thay đổi cấu hình hay ghi bút toán trên hệ thống sản xuất.

## 1. Quyết toán trả lời câu hỏi nào?

**Quyết toán (settlement)** phân bổ giá trị đã tập hợp trên đối tượng gửi sang một hoặc nhiều đối tượng nhận. Khi quyết toán chi phí, hệ thống tạo dòng ghi có đối tượng gửi và ghi nợ đối tượng nhận; dòng chi phí gốc vẫn còn để truy vết. SAP mô tả settlement rule là tập hợp quy tắc phân phối và tham số tại đối tượng gửi. [SAP Learning: Generating Settlement Rules](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/generating-settlement-rules)

Ví dụ minh họa, đơn vị triệu đồng:

| Dòng | WBS tập hợp chi phí | Cost center nhận |
|---|---:|---:|
| Chi phí nguồn | Nợ 5,1 | 0 |
| Quyết toán nội bộ | Có 5,1 | Nợ 5,1 |
| Số dư ròng của phần chi phí cần quyết toán | 0 | 5,1 |

Đây không phải hai lần phát sinh chi phí 5,1. Báo cáo toàn doanh nghiệp không được cộng dòng nguồn tại WBS và dòng nhận tại cost center thành 10,2 mà bỏ qua dòng ghi có quyết toán.

Cần phân biệt các câu hỏi sau:

| Câu hỏi nghiệp vụ | Bằng chứng chính |
|---|---|
| Dịch vụ đã thực hiện và đủ điều kiện ghi nhận doanh thu chưa? | Giờ làm, phê duyệt, nghiệm thu và quy tắc ghi nhận |
| Khách đang nợ bao nhiêu? | Hóa đơn, chứng từ giảm, thu tiền, khoản phải thu mở |
| Chi phí được tập hợp ở đâu? | Chứng từ nguồn gắn WBS và dòng chi phí |
| Sau quyết toán, bộ phận hoặc tài sản nào chịu giá trị? | Quy tắc, chứng từ quyết toán, dòng nhận |
| Dự án còn nghĩa vụ chưa xử lý không? | Cam kết mở, giờ bị trả, chứng từ chờ và kiểm tra đóng dự án |

Vì vậy, quyết toán không thay thế nghiệm thu, lập hóa đơn, thu tiền hay xử lý tranh chấp. Số dư WBS bằng không cũng không phải bằng chứng khách đã thanh toán.

## 2. Chọn đối tượng nhận theo bản chất dự án

### 2.1. Ma trận quyết định

Bảng dưới là định hướng thiết kế, không phải lệnh gán mặc định. Người phụ trách nghiệp vụ và kế toán phải xác nhận dòng nào phù hợp với dự án cụ thể.

| Bản chất dự án | Đối tượng nhận cần xem xét | Câu hỏi phải chốt trước khi chọn |
|---|---|---|
| Tập hợp chi phí nội bộ, không mang doanh thu | Cost center chịu chi phí; hoặc đối tượng CO/WBS khác nếu mô hình yêu cầu | Bộ phận nào thực sự chịu chi phí? Đối tượng đó là nơi nhận cuối hay chỉ trung gian? |
| Đầu tư tạo tài sản | Tài sản dở dang AuC trong giai đoạn đầu tư, tài sản hoàn thành khi đủ điều kiện | Khoản nào được vốn hóa? Investment profile và thiết kế FI-AA nào áp dụng? |
| Dự án bán cho khách, có chi phí và doanh thu | Profitability segment hoặc đối tượng mang doanh thu phù hợp thiết kế | Muốn phân tích biên lợi nhuận theo đặc tính nào? Có results analysis hoặc cơ chế khác không? |
| Cấu trúc tập hợp nhiều cấp | WBS/đối tượng trung gian được thiết kế, sau đó đến nơi nhận cuối | Cấp nào tập hợp, cấp nào quyết toán? Có đường vòng hay quyết toán trùng không? |

Danh sách loại nhận hợp lệ về kỹ thuật không có nghĩa mọi loại đều phù hợp với mọi giá trị. Đặc biệt, doanh thu không được tùy tiện chuyển sang cost center; SAP giới hạn các đối tượng có thể nhận doanh thu. [SAP Help: Settlement Senders and Receivers](https://help.sap.com/docs/SAP_ERP/29e1b7170a344430b27643ca050d4247/3487d0531d8b4208e10000000a174cb4.html)

### 2.2. Dự án đầu tư không đồng nghĩa mọi chi phí đều vốn hóa

Với dự án đầu tư có cấu hình tương ứng, chi phí đủ điều kiện được chuyển sang AuC rồi sang tài sản hoàn thành. Cần tách phần không vốn hóa theo chính sách kế toán được phê duyệt. Việc settlement profile cho phép loại nhận tài sản không tự chứng minh điều kiện ghi nhận tài sản. [SAP Help: Assets Under Construction: Management and Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/894dbc43f6d34a7aaf23d5fed6794aad.html)

Trong DV-07, đề bài quy định chi phí ghi ở tháng phát sinh, không vốn hóa. Vì vậy, không được chọn AuC chỉ để đưa số dư WBS về không. Một nhánh thực hành về tài sản phải là tình huống khác, có dữ kiện và chính sách riêng.

### 2.3. Dự án khách hàng cần giữ logic lợi nhuận

Không sao chép quy tắc “100% sang cost center” của dự án chi phí sang WBS đang mang doanh thu. Nếu dùng mô hình PS cổ điển có results analysis, cần xác định đúng phần tử thực hiện phân tích và quyết toán; không mặc nhiên tạo quy tắc độc lập cho mọi WBS con.

SAP phân biệt kết quả quyết toán khi có results analysis với trường hợp quyết toán chi phí/doanh thu thực tế. Với costing-based CO-PA, còn phải kiểm tra ánh xạ sang value field; không áp dụng cơ học cấu trúc này cho Margin Analysis. [SAP Learning: Executing a Settlement](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/executing-a-settlement)

**Nguyên tắc lựa chọn:** xác định nơi cần trình bày chi phí và kết quả trước, sau đó mới kiểm tra cấu hình có cho phép đường đi đó. Không làm ngược bằng cách chọn đối tượng nào hệ thống chấp nhận rồi coi đó là đáp án nghiệp vụ.

## 3. Bốn lớp phải kiểm tra riêng

| Thành phần | Câu hỏi nó giải quyết | Không nên nhầm với |
|---|---|---|
| Settlement profile | Có quyết toán không; cho phép loại nhận nào; đề xuất cấu trúc nào? | Một dòng chỉ rõ CC-20 nhận 100% |
| Settlement rule | Đối tượng này phân phối sang ai, bao nhiêu, loại quyết toán nào và trong kỳ nào? | Toàn bộ cấu hình dùng chung |
| Allocation structure | Chi phí nguồn được xử lý dưới khoản mục/tài khoản nào khi quyết toán theo loại nhận? | Quy tắc chọn nơi nhận theo từng nhóm nguồn |
| Source structure | Nếu cần, nhóm nguồn chi phí nào áp dụng bộ quy tắc phân phối nào? | Chỉ đổi tên khoản mục chi phí |

### 3.1. Settlement profile: hàng rào, không phải chứng nhận đúng

Đối chiếu profile trên chính WBS với thiết kế dự án. Kiểm tra trạng thái cho phép quyết toán, loại nhận, phương pháp phân phối và các cấu trúc được gán. Profile có thể được đề xuất từ cấu hình cấp cao hơn; vẫn phải đọc giá trị thực tế trên đối tượng.

Tài liệu SAP xác định profile chứa tham số như loại nhận và cách phân phối được phép. Quy tắc cụ thể vẫn phải phù hợp với profile đó. [SAP Help: Assets Under Construction: Management and Settlement](https://help.sap.com/docs/SAP_S4HANA_CLOUD/3e5fcf2c768746049b5627bd5a42f720/894dbc43f6d34a7aaf23d5fed6794aad.html)

Ví dụ: “Cost center được phép” chỉ giúp vượt một điều kiện kỹ thuật. Bạn còn phải chứng minh CC-20 đúng trách nhiệm, có hiệu lực và không bị khóa cho nghiệp vụ cần thực hiện.

### 3.2. Settlement rule: đọc đủ một dòng phân phối

Với bài thử 100% sang CC-20, ghi nhận ít nhất:

| Thuộc tính | Điều cần kiểm tra |
|---|---|
| Đối tượng gửi | Đúng bản sao WBS-20 dành cho tập hợp chi phí nội bộ |
| Loại nhận và mã nhận | Cost center và đúng CC-20, không chỉ trùng tên mô tả |
| Phương pháp phân phối | Theo tỷ lệ; dòng mẫu 100% |
| Loại quyết toán | Phù hợp mục đích và phạm vi kỳ đã chọn |
| Hiệu lực | Bao phủ kỳ/năm tài chính thực hành |
| Source assignment | Để trống nếu không dùng phân tách nguồn, hoặc gán đúng thiết kế |
| Quy tắc khác đang hiệu lực | Không có dòng cạnh tranh khiến cùng giá trị đi thêm nơi khác |

Quy tắc theo tỷ lệ, số tương đương và số tiền cố định không được đọc như nhau. Ví dụ học tập:

- Hai tỷ lệ 60% và 40% phân phối toàn bộ cùng một cơ sở 5,1 thành 3,06 và 2,04.
- Hai số tương đương 3 và 2 có cùng kết quả trên cơ sở đó: 5,1 × 3/5 và 5,1 × 2/5.
- Một số tiền cố định 3 triệu không có nghĩa “phần còn lại tự sang CC-20”. Phải xác định cách xử lý phần còn lại và kiểm tra giới hạn của phương thức đang dùng.

Khi kiểm tra tỷ lệ, cộng trong **cùng nhóm nguồn, cùng loại quyết toán và cùng hiệu lực**. Không cộng mọi dòng lịch sử hoặc các nhóm nguồn độc lập thành một tỷ lệ chung. Tính “100%” là tiêu chí của bài thử toàn bộ chi phí này, không phải yêu cầu vô điều kiện cho mọi thiết kế quyết toán một phần.

SAP cho phép quy định thời hạn áp dụng dòng phân phối và lưu ý quy tắc số tiền cố định có thể dẫn đến phân bổ vượt chi phí nếu thiết kế không đúng. [SAP Help: Distribution Rule](https://help.sap.com/docs/SAP_ERP/344eeec6ef34438dbce0a2cb90701130/3a87d0531d8b4208e10000000a174cb4.html)

### 3.3. Allocation structure: đủ phạm vi, đúng cách thể hiện

Từ danh sách chi phí thực tế, lập bảng phủ:

| Nhóm nguồn của bài thử | Giá trị triệu đồng | Câu hỏi kiểm tra |
|---|---:|---|
| Chi phí nội bộ ban đầu | 3,6 | Tất cả tài khoản/khoản mục nguồn thực có được bao phủ không? |
| Dịch vụ thuê ngoài đã nghiệm thu | 1,5 | Khoản mục của dòng mới có thuộc ánh xạ không? |
| Tổng phải xử lý | 5,1 | Có khoản nào thiếu hoặc bị xếp chồng nhóm không? |

Không gán số tài khoản chuẩn giả định. Hãy lấy tài khoản thực có trong môi trường học tập hoặc đặt nhãn minh họa và ghi rõ đó là mô phỏng.

Allocation structure quy định cho từng assignment và loại nhận việc giữ khoản mục gốc hay dùng khoản mục quyết toán. Vì vậy, báo cáo nơi nhận có thể thể hiện khác với báo cáo nguồn mà vẫn đúng; cần đối chiếu theo ánh xạ. [SAP Help: G/L Accounts and Cost Elements for Settlement](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6bcb3e6679b4a31a9441939ec9430db/62a1c6535e601e4be10000000a174cb4.html)

Một lỗi thường gặp là ánh xạ đã đủ cho 3,6 nhưng chưa có khoản mục của dịch vụ 1,5. Không đổi mã tài khoản của chứng từ nghiệp vụ chỉ để né lỗi quyết toán. Cần xác minh chứng từ nguồn trước, rồi sửa cấu hình ánh xạ trong phạm vi được phê duyệt nếu đó mới là nguyên nhân.

### 3.4. Source structure: khi nhóm nguồn cần đường đi khác nhau

Nếu mọi chi phí của bài thử đều về CC-20 theo cùng tỷ lệ, không tự thêm source structure chỉ để làm cấu hình phức tạp hơn. Nếu nghiệp vụ cần phân phối theo nguồn, từng source assignment phải có quy tắc phù hợp.

Ví dụ thiết kế độc lập: nhóm “chi phí nội bộ” về cost center A, nhóm “dịch vụ ngoài” về cost center B. Source structure quyết định nhóm chi phí nào dùng bộ phân phối nào, không thay thế việc xác định tài khoản quyết toán.

SAP minh họa một source assignment có thể gắn với nhiều dòng phân phối và tỷ lệ riêng. [SAP Help: Settlement Rule with Source Structure](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a6bcb3e6679b4a31a9441939ec9430db/b6a1c6535e601e4be10000000a174cb4.html)

**Phân biệt bằng hai câu hỏi:**

- “Nhóm chi phí này đi sang ai?” → xem source assignment và distribution rule.
- “Tại nơi nhận, nhóm chi phí này được ghi dưới khoản mục nào?” → xem allocation structure và loại nhận.

## 4. Phạm vi kỳ và đường đi trong cấu trúc dự án

### 4.1. Không nhầm PER với FUL

Theo cơ chế quyết toán cổ điển, quyết toán định kỳ xét chi phí của kỳ chỉ định; quyết toán toàn bộ xét các kỳ đến kỳ chỉ định. Cần đọc kết hợp loại trong quy tắc với tham số chạy, không chỉ dựa vào chữ “cuối kỳ”. [SAP Learning: Generating Settlement Rules](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/generating-settlement-rules)

Khi thực hành:

1. Ghi rõ năm tài chính và kỳ được chọn.
2. Xác nhận lịch năm tài chính. “Tháng 6” không tự động là kỳ 006 trong mọi công ty.
3. Chụp số liệu nguồn theo đúng phạm vi đó.
4. Tách khoản đã quyết toán khỏi khoản còn đủ điều kiện quyết toán.
5. Kiểm tra kỳ hạch toán mở và quyền thực hiện trước khi thử ghi thật trong sandbox.

FUL không phải một nút đóng dự án, và bản thân việc quyết toán không xác nhận hoàn tất nghĩa vụ nghiệp vụ.

### 4.2. Trực tiếp hay qua cấp trung gian?

Có thể thiết kế đối tượng gửi đi trực tiếp ra nơi nhận cuối, hoặc qua tầng tập hợp. Trong mô hình nhiều cấp, phải chỉ rõ mỗi mũi tên và thứ tự xử lý. [SAP Learning: Executing a Settlement](https://learning.sap.com/courses/project-financials-control-in-sap-s-4hana/executing-a-settlement)

Ví dụ đối chiếu thiết kế, không phải cấu trúc bắt buộc:

```text
Phương án A: WBS con ───────────────> nơi nhận cuối

Phương án B: đối tượng tập hợp
             └──> WBS tổng hợp ────> nơi nhận cuối
```

Trong hồ sơ kiểm tra, liệt kê:

| Điểm kiểm soát | Câu hỏi |
|---|---|
| Tính đầy đủ | Tất cả giá trị cần chuyển đã có đường đi chưa? |
| Không trùng | Có cùng giá trị được đưa trực tiếp ra ngoài và đưa tiếp qua cấp trên không? |
| Không vòng | Có đường từ A sang B rồi từ B quay lại A không? |
| Trách nhiệm | Ai xác nhận nơi nhận cuối đúng nghiệp vụ? |
| Tổng hợp | Báo cáo có loại trừ các chuyển nội bộ khi cộng toàn dự án không? |

Không tự động quyết toán toàn bộ WBS con chỉ vì chúng nằm dưới một WBS tổng hợp. Phải theo thiết kế thực tế của đối tượng tập hợp, đối tượng có doanh thu và phần tử phân tích kết quả.

## 5. Quy trình kiểm chứng đề xuất

Đây là bộ kiểm soát phục vụ bài học, có thể thực hiện bằng giao diện được cung cấp trong hệ thống đào tạo hoặc bằng sổ mô phỏng có ghi rõ phương pháp.

### Bước 1: Chốt mục đích và ranh giới dữ liệu

Lập phiếu ngắn gồm: bản sao dự án, WBS gửi, loại dự án, mục đích nhận, kỳ/năm, đồng tiền, loại giá trị và cách xác định cơ sở quyết toán. Ghi rõ đây là dự án chi phí nội bộ hay dự án khách hàng.

Không chỉ ghi “WBS-20”, vì mã giống nhau ở hai bản sao vẫn có thể dẫn đến nhầm số liệu.

### Bước 2: Kiểm tra dữ liệu chủ và trạng thái

- WBS gửi là đối tượng tập hợp chi phí thực trong thiết kế, không nhầm WBS thống kê.
- Đúng profile và cấu trúc được gán trên chính đối tượng.
- Đối tượng nhận tồn tại, đúng đơn vị tổ chức và có hiệu lực.
- Không có khóa hoặc trạng thái ngăn nghiệp vụ cần chạy.
- Nếu khác công ty hoặc phạm vi CO, phải xác minh thiết kế liên công ty tương ứng; không suy rằng cùng mã nhận là đủ.
- Xác định ai được phép sửa quy tắc và ai được phép thực hiện quyết toán.

Không tự sửa một profile dùng chung chỉ để một dự án thử nghiệm chạy qua.

### Bước 3: Kiểm tra nguồn và cơ sở

Lấy báo cáo dòng chi phí của đối tượng gửi trước quyết toán. Phân biệt:

- Chi phí đã hạch toán.
- Cam kết chưa thực hiện.
- Ngân sách được cấp.
- Dòng quyết toán trước đây.
- Giá trị ghi nhận doanh thu hoặc kết quả phân tích, nếu thiết kế có sử dụng.

Không dùng tổng “thực chi + cam kết” làm cơ sở quyết toán chi phí thực tế của bài thử. Cam kết cần được xử lý trong quy trình mua hàng và đóng nghĩa vụ, không biến thành chi phí chỉ nhờ quyết toán.

### Bước 4: Kiểm tra quy tắc và ánh xạ

Đọc từng dòng phân phối còn hiệu lực. Tính số kỳ vọng theo nhóm nguồn. Đối chiếu tài khoản nguồn với allocation structure; nếu có source structure, kiểm tra assignment và tỷ lệ theo từng nhóm.

Bảng kiểm bắt buộc của bài thử:

```text
Cơ sở đủ điều kiện:       5.100.000 VND
Đối tượng nhận:           CC-20
Tỷ lệ cùng phạm vi:       100%
Giá trị kỳ vọng:          5.100.000 VND
Phần chưa có đường đi:    0
```

### Bước 5: Thử trước, lưu lỗi theo đối tượng

Nếu môi trường hỗ trợ test run, dùng chế độ thử trước và đọc log chi tiết. Nếu không có chức năng đó, ghi rõ đang dùng bảng mô phỏng, chưa có chứng từ SAP thực tế.

Một log tổng “hoàn tất” chưa đủ. Phải xác định WBS nào được xử lý, đối tượng nào bị bỏ qua, giá trị nào bằng không và lý do. Không coi “không có dữ liệu để xử lý” là bằng chứng đã chuyển đủ 5,1.

### Bước 6: Đối chiếu sau khi chạy trong sandbox được phép

Giữ cùng bộ lọc với trước khi chạy. Truy chứng từ từ đối tượng gửi đến nhận:

| Bằng chứng | Điều cần khớp |
|---|---|
| Dòng nguồn | Có tổng 5,1 triệu theo phạm vi đã chốt |
| Dòng quyết toán tại WBS | Có giá trị ghi có 5,1 triệu gắn với lượt chạy |
| Dòng nhận tại CC-20 | Có giá trị ghi nợ 5,1 triệu tương ứng |
| Số dư cần quyết toán | Về 0 cho tập giá trị của bài thử |
| Lịch sử chi phí | Dòng nguồn vẫn tra được |
| Đồng tiền | Không so lẫn VND với đồng tiền báo cáo khác |
| Dấu vết | Ghi mã chứng từ thực tế, kỳ, đối tượng và thời điểm kiểm tra |

Nếu có chênh lệch làm tròn hoặc quy đổi, phải lượng hóa và giải thích riêng. Không dùng một nhãn “do hệ thống” để chấp nhận sai lệch chưa biết nguyên nhân.

### Bước 7: Kiểm tra chạy lại và chi phí đến muộn

Trong bản sao không có phát sinh mới, chạy lại cùng phạm vi không được tạo thêm một lần chuyển 5,1. Nếu phát sinh chi phí muộn, cần kiểm tra số bổ sung và phần đã chuyển, không nhân đôi tổng nguồn.

Nếu quy tắc sai sau khi đã ghi nhận, không xóa dấu vết hoặc sửa chứng từ gốc cho số cân giả tạo. Lập phương án điều chỉnh/đảo quyết toán phù hợp chức năng, lịch sử và kỳ mở, sau đó mới chạy lại theo quyền được cấp.

## 6. Thực hành DV-07: bản sao tập hợp chi phí nội bộ

### 6.1. Đề bài

Dùng **bản sao riêng** của PS-07/WBS-20 để kiểm tra WBS và quyết toán. Không cộng các giao dịch thử dưới đây vào sổ dự án dịch vụ gốc.

Dữ kiện ban đầu, đơn vị triệu đồng:

| Chỉ tiêu | Giá trị |
|---|---:|
| Ngân sách WBS-20 | 10 |
| Thực chi | 3,6 |
| Cam kết mở | 4 |
| Ngân sách khả dụng theo công thức của bài | 2,4 |

Từ trạng thái ban đầu này:

1. Nghiệm thu dịch vụ thuê ngoài 1,5 trên cam kết 4. Sự kiện làm thực chi tăng, đồng thời giảm đúng phần cam kết đã thực hiện.
2. Đóng phần chưa thực hiện, giải phóng cam kết còn lại 2,5.
3. Trong bản sao tập hợp chi phí nội bộ, thiết kế quy tắc mẫu chuyển **100% chi phí 5,1 về CC-20**.
4. Kiểm tra đúng đối tượng nhận theo profile và cấu trúc đang áp dụng.
5. Kiểm chứng số dư cần quyết toán về không, nguồn và dòng nhận truy được.
6. Xử lý việc còn treo như giờ bị trả; không dùng quyết toán để giả lập việc phê duyệt giờ.
7. Ghi rõ có dùng SAP sandbox hay bảng mô phỏng. Không tự nhận có chứng từ SAP khi chỉ tính trên bảng.

**Giới hạn của bài:** không thực hiện các đơn mua bổ sung của nhánh thử cảnh báo ngân sách; không sử dụng hồ sơ sửa chữa SC-07; không đưa doanh thu hoặc khoản phải thu vào bản sao tập hợp chi phí này.

### 6.2. Yêu cầu nộp kết quả trước khi xem đáp án

Chuẩn bị bốn bảng:

- Chuyển động thực chi và cam kết sau từng sự kiện.
- Lý do chọn CC-20 thay vì tài sản hoặc đối tượng nhận doanh thu.
- Bộ quy tắc còn hiệu lực và bảng phủ tài khoản nguồn.
- Đối chiếu nguồn, quyết toán, số nhận và phần dư.

Trả lời thêm:

1. Nếu chỉ có 3,6 được quyết toán, số nào chưa được xử lý và nên kiểm tra gì?
2. Nếu CC-20 nhận 5,1 nhưng WBS không có dòng ghi có tương ứng, có đủ bằng chứng hoàn tất không?
3. Có thể kết luận dự án không còn khoản phải thu vì WBS đã về không không?
4. Sau quyết toán, có được cộng 5,1 tại WBS và 5,1 tại CC-20 thành chi phí dự án 10,2 không?

## 7. Tự đối chiếu kết quả

### 7.1. Sổ thực chi và cam kết

| Thời điểm | Thực chi | Cam kết mở | Thực chi + cam kết | Khả dụng |
|---|---:|---:|---:|---:|
| Ban đầu | 3,6 | 4 | 7,6 | 2,4 |
| Sau nghiệm thu 1,5 | 5,1 | 2,5 | 7,6 | 2,4 |
| Sau đóng phần chưa thực hiện | 5,1 | 0 | 5,1 | 4,9 |

Công thức minh họa:

```text
Thực chi sau nghiệm thu = 3,6 + 1,5 = 5,1
Cam kết sau nghiệm thu = 4 - 1,5 = 2,5
Cam kết sau đóng phần còn lại = 2,5 - 2,5 = 0
Khả dụng trước quyết toán = 10 - 5,1 - 0 = 4,9
```

Nghiệm thu không tạo thêm 1,5 cam kết: đó là chuyển phần đã thực hiện từ cam kết sang thực chi. Số khả dụng 4,9 là kết quả của công thức ngân sách trong bài tại điểm này. Không suy rằng bút toán quyết toán sau đó tự hoàn trả toàn bộ ngân sách; cách cập nhật kiểm soát ngân sách phải kiểm tra theo cấu hình thực tế.

### 7.2. Quy tắc và kết quả mẫu

| Nội dung | Kỳ vọng |
|---|---|
| Bản chất | Bản sao tập hợp chi phí nội bộ, không mang doanh thu |
| Nguồn chi phí | 3,6 ban đầu + 1,5 dịch vụ đã nghiệm thu |
| Đối tượng nhận | CC-20 đúng dữ liệu chủ và phạm vi được phép |
| Quy tắc phân phối | 100% trong cùng nhóm nguồn/hiệu lực áp dụng |
| Giá trị quyết toán | 5,1 triệu đồng |
| Dòng tại WBS | Ghi có 5,1 triệu cho phần chi phí được quyết toán |
| Dòng nhận | CC-20 ghi nợ 5,1 triệu |
| Phần dư cần quyết toán | 0 |
| Cam kết còn mở của bài | 0, được xử lý trước quyết toán |
| Điều không thay đổi | Bằng chứng chi phí nguồn vẫn còn |

Các số này là kỳ vọng của tình huống, không chứng minh một cấu hình cụ thể đã chạy đúng khi chưa có readback báo cáo hoặc chứng từ thực tế.

### 7.3. Giải thích các câu hỏi

1. **Thiếu 1,5 triệu.** Kiểm tra dịch vụ đã được hạch toán chưa, đúng WBS và kỳ chưa, allocation structure có bao phủ khoản mục mới không, source assignment và quy tắc có phù hợp không. Không chỉ sửa tỷ lệ 100% thành số lớn hơn.
2. **Chưa đủ bằng chứng.** Dòng tại CC-20 có thể thuộc nghiệp vụ khác. Phải có liên kết đến đúng WBS và chứng từ quyết toán trong phạm vi đang kiểm tra.
3. **Không.** Dư nợ khách hàng và số dư chi phí cần quyết toán là hai phép đối chiếu khác nhau.
4. **Không.** Đó là cộng trùng giá trị nguồn và giá trị chuyển nội bộ mà bỏ qua dòng ghi có.

### 7.4. Hàng rào bảo vệ sổ DV-07 gốc

Trong sổ dịch vụ gốc, WBS-20 có chi phí 3,6 triệu; việc duyệt bổ sung 3 giờ ngày 04/07 chỉ hoàn thiện hồ sơ của giờ đã làm, không tạo giờ hay chi phí mới. Bản sao kiểm tra ngân sách nhận thêm 1,5 nên có cơ sở quyết toán 5,1. Hai số đúng ở hai phạm vi khác nhau.

Sau chứng từ giảm giá ngày 12/07, khoản phải thu còn mở của dự án gốc là 1,5 triệu đồng. Không được dùng quy tắc chuyển chi phí sang CC-20 để xóa khoản này. Trạng thái kỹ thuật của dự án và việc theo dõi khoản phải thu phải được kiểm soát độc lập.

## 8. Chẩn đoán sai lệch thường gặp

| Hiện tượng | Giả thuyết cần kiểm tra | Cách xử lý có kiểm soát |
|---|---|---|
| Không chấp nhận CC-20 | Sai loại nhận, profile không cho phép, dữ liệu chủ/hiệu lực hoặc khóa | Đối chiếu thiết kế và thông báo cụ thể; không mở rộng profile dùng chung tùy tiện |
| Chỉ chuyển 3,6 thay vì 5,1 | Dòng 1,5 chưa hạch toán, sai kỳ/WBS hoặc thiếu ánh xạ | Truy dòng 1,5 từ chứng từ dịch vụ đến bảng phủ |
| Chuyển đủ nhưng sai cost center | Nhầm mã hoặc quy tắc được sao chép/kế thừa | Kiểm tra người chịu chi phí, hiệu lực và lịch sử quy tắc |
| Có quy tắc nhưng không có giá trị | Không có cơ sở đủ điều kiện hoặc đã chuyển trước đó | Đối chiếu lịch sử và tham số chạy; không tự tạo thêm chi phí |
| Phần dư chưa bằng không | Tỷ lệ chưa phủ, nguồn bị bỏ sót, kỳ không đúng hoặc giá trị chưa đủ điều kiện | Tách chênh lệch theo nhóm nguồn thay vì nhìn mỗi tổng |
| WBS và nơi nhận dùng khoản mục khác nhau | Thiết kế dùng khoản mục quyết toán thay vì giữ khoản mục gốc | Đối chiếu allocation structure trước khi kết luận sai |
| Cam kết còn 2,5 dù WBS đã chuyển chi phí | Phần mua chưa thực hiện chưa đóng | Xử lý chứng từ mua còn mở; không coi quyết toán là đóng cam kết |
| Báo cáo dự án tăng chi phí sau settlement | Cộng cả nguồn và nhận, bỏ qua bút toán ghi có | Sửa phạm vi và logic tổng hợp, không đảo nghiệp vụ chỉ để làm đẹp số |
| WBS ròng bằng không nhưng khách còn nợ | Đang so hai loại số dư khác nhau | Đọc sổ phải thu riêng; tiếp tục theo dõi khoản tranh chấp |

## 9. Tiêu chí hoàn thành bài học

Bạn chỉ kết luận bài thử đạt khi có đủ cả ba lớp:

1. **Đúng nghiệp vụ:** CC-20 là nơi chịu chi phí của bản sao nội bộ; không lấy quy tắc này áp dụng sang dự án đầu tư hay khách hàng một cách máy móc.
2. **Đúng quy tắc và cấu hình:** profile, loại nhận, tỷ lệ, hiệu lực, phạm vi nguồn và tài khoản quyết toán phù hợp.
3. **Đúng bằng chứng:** 5,1 triệu được chuyển đúng một lần, có dòng ghi có tại WBS và dòng ghi nợ ở nơi nhận, phần dư của tập giá trị kiểm tra bằng không, lịch sử nguồn còn truy được.

Kết luận mẫu khi chỉ mô phỏng:

> Trong bản sao tập hợp chi phí nội bộ DV-07, cơ sở quyết toán là 5,1 triệu đồng sau khi xử lý hết cam kết. Quy tắc mẫu 100% về CC-20 cho số nhận kỳ vọng 5,1 triệu và số dư cần quyết toán bằng không. Kết quả được đối chiếu trên sổ mô phỏng, chưa phải xác nhận đã ghi bút toán SAP. Không làm thay đổi sổ dự án dịch vụ gốc hoặc khoản phải thu còn mở.
