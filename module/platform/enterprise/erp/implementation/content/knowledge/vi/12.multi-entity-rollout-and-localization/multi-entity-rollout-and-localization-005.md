# Thiết kế quy tắc tiền tệ, tỷ giá, làm tròn và kỳ tài chính cho hai pháp nhân

## 1. Mục tiêu: một tập đoàn, hai pháp nhân, quy tắc rõ ràng

Khi triển khai ERP cho nhiều pháp nhân, cùng một giao dịch có thể được nhìn nhận ở nhiều góc độ: đồng tiền khách hàng sử dụng, đồng tiền ghi sổ của pháp nhân, đồng tiền báo cáo tập đoàn, quy tắc quy đổi, cách làm tròn và kỳ kế toán. Nếu cấu hình chỉ theo một công ty mẫu rồi sao chép nguyên trạng, doanh nghiệp có thể gặp sai lệch tỷ giá, chênh lệch làm tròn, khóa nhầm kỳ hoặc báo cáo hợp nhất không nhất quán.

Bài học này thuộc module **ERP_IMPLEMENTATION**, tập trung vào việc lập kế hoạch và triển khai ERP từ lựa chọn giải pháp đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Phạm vi cụ thể là thiết kế bộ quy tắc cho **hai pháp nhân** có đồng tiền chức năng và lịch tài chính khác nhau.

Sau bài học, người học có thể:

1. Phân biệt đồng tiền giao dịch, đồng tiền chức năng/ghi sổ và đồng tiền báo cáo tập đoàn.
2. Xác định nguồn tỷ giá, loại tỷ giá, ngày hiệu lực, độ chính xác và quy tắc áp dụng theo sự kiện.
3. Phân biệt chênh lệch tỷ giá đã thực hiện và chưa thực hiện; truy vết ảnh hưởng tới công nợ, tiền, tài sản và báo cáo hợp nhất.
4. Thiết kế quy tắc làm tròn nhất quán ở cấp dòng, chứng từ, thuế, quy đổi tiền tệ và bút toán.
5. Thiết lập lịch tài chính, kỳ ghi sổ, ngày khóa sổ và ánh xạ kỳ báo cáo giữa hai pháp nhân.
6. Chuyển các quy tắc thành cấu hình, dữ liệu migration, kịch bản SIT/UAT và tiêu chí nghiệm thu.

**Kết quả cần có** là một bộ chính sách được chủ tài chính/kế toán phê duyệt, ma trận cấu hình theo pháp nhân, bảng tỷ giá có nguồn và ngày hiệu lực, quy tắc làm tròn, lịch tài chính, sơ đồ ánh xạ kỳ và bộ bằng chứng đối soát. ERP phải giữ được cả dữ liệu gốc lẫn số liệu quy đổi để người dùng giải thích được chênh lệch.

> Tên công ty, tỷ giá, ngày, số tiền, thuế suất và quy tắc trong bài là **giả định phục vụ học tập**. Chuẩn mực kế toán, quy định thuế, quy định ngoại hối và yêu cầu báo cáo của từng quốc gia cần được chuyên gia có thẩm quyền xác nhận trước khi cấu hình hệ thống thực tế.

## 2. Phân biệt ba lớp tiền tệ

Trong môi trường nhiều pháp nhân, không thể chỉ có một trường “currency” dùng cho mọi mục đích.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Transaction currency – tiền tệ giao dịch** | Đồng tiền ghi trên hóa đơn, đơn hàng, khoản thu/chi hoặc hợp đồng | Công ty Singapore nhận hóa đơn USD 10.000. |
| **Functional/local currency – tiền tệ chức năng/ghi sổ** | Đồng tiền của môi trường kinh tế chính nơi pháp nhân hoạt động, được xác định theo chính sách kế toán áp dụng; thường là đồng tiền ghi sổ địa phương | Pháp nhân Việt Nam dùng VND; pháp nhân Singapore dùng SGD trong ví dụ. |
| **Presentation/group currency – tiền tệ trình bày/hợp nhất** | Đồng tiền dùng để lập báo cáo tập đoàn | Tập đoàn trình bày báo cáo hợp nhất bằng USD. |

Một chứng từ có thể đồng thời lưu:

- Số tiền và mã tiền tệ giao dịch gốc.
- Tỷ giá và ngày tỷ giá được áp dụng.
- Số tiền quy đổi sang đồng tiền chức năng của pháp nhân.
- Thông tin điều chỉnh tỷ giá khi thanh toán hoặc đánh giá lại cuối kỳ.
- Số tiền được dịch sang đồng tiền báo cáo tập đoàn trong quá trình hợp nhất.

Không được ghi đè số tiền gốc bằng số đã quy đổi. Nếu chỉ giữ số VND/SGD sau quy đổi, doanh nghiệp khó tái lập số phải thu bằng USD, kiểm tra tỷ giá tại ngày hóa đơn hoặc giải thích chênh lệch khi thu tiền.

### Phân biệt đồng tiền pháp nhân và đồng tiền báo cáo

Đồng tiền pháp nhân không nhất thiết trùng đồng tiền báo cáo tập đoàn. Pháp nhân có thể ghi sổ bằng đồng tiền chức năng của mình, trong khi báo cáo hợp nhất dịch số liệu sang đồng tiền trình bày theo chính sách của tập đoàn. **Không nên đổi đồng tiền ghi sổ của pháp nhân chỉ để thuận tiện cho báo cáo hợp nhất** nếu điều đó không phù hợp cơ sở kế toán và quy định áp dụng.

### Khi nào cần nhiều sổ hoặc nhiều lớp báo cáo?

Một pháp nhân có thể phải lập báo cáo theo cơ sở kế toán địa phương và đồng thời cung cấp số liệu theo chính sách tập đoàn. Tùy ERP và yêu cầu quản trị, có thể dùng:

- Một sổ địa phương và lớp điều chỉnh/hợp nhất ở cấp tập đoàn.
- Nhiều ledger hoặc accounting book với quy tắc ghi nhận khác nhau.
- Một sổ nguồn kèm mapping tài khoản, điều chỉnh và quy trình báo cáo riêng.

Việc chọn mô hình cần căn cứ yêu cầu kiểm toán, pháp lý, độ phức tạp và khả năng sản phẩm; không phải mọi dự án đều cần nhiều ledger.

## 3. Mô hình hai pháp nhân dùng xuyên suốt bài học

Để minh họa, giả sử tập đoàn **Northstar Group** có hai pháp nhân:

| Thuộc tính | NS Việt Nam (VN01) | NS Singapore (SG01) |
|---|---|---|
| Quốc gia/vùng hoạt động | Việt Nam | Singapore |
| Đồng tiền chức năng/ghi sổ giả định | VND | SGD |
| Đồng tiền báo cáo tập đoàn | USD | USD |
| Lịch tài chính địa phương giả định | Năm dương lịch, tháng 1–12 | Năm tài chính tháng 4–tháng 3 |
| Hệ thống nghiệp vụ | ERP dùng chung theo pháp nhân, tích hợp ngân hàng và hóa đơn địa phương | ERP dùng chung theo pháp nhân, tích hợp ngân hàng và hóa đơn địa phương |
| Báo cáo tập đoàn | Ánh xạ VND sang USD | Ánh xạ SGD sang USD |

**Giả định quản trị:** tập đoàn muốn hợp nhất theo năm dương lịch. VN01 có kỳ địa phương từ tháng 1 đến tháng 12. SG01 có năm tài chính bắt đầu tháng 4 và kết thúc tháng 3 năm sau. Doanh nghiệp phải thiết kế cách lấy dữ liệu theo ngày giao dịch để lập báo cáo tập đoàn, đồng thời vẫn giữ kỳ địa phương phục vụ báo cáo pháp nhân.

Ví dụ ngày **15/05/2027**:

- VN01: kỳ địa phương FY2027, kỳ tháng 05.
- SG01: FY2027/28, kỳ địa phương P02 (tháng thứ hai của năm tài chính bắt đầu tháng 4/2027).
- Tập đoàn: kỳ báo cáo tháng 05/2027.

Ngày **31/03/2028**:

- SG01: kỳ P12 và kết thúc FY2027/28.
- VN01: FY2028, kỳ tháng 03.
- Tập đoàn theo lịch dương: kỳ tháng 03/2028.

Đây là ví dụ về ánh xạ lịch, không có nghĩa mọi tập đoàn phải chọn năm dương lịch. Điều quan trọng là **ngày hạch toán, kỳ địa phương, kỳ tập đoàn và lịch chốt** được xác định rõ, có thể truy ngược.

## 4. Thiết kế cấu hình tiền tệ theo pháp nhân

### 4.1. Ma trận cấu hình cơ bản

| Cấu hình | VN01 | SG01 | Cấp tập đoàn |
|---|---|---|---|
| Legal entity ID | VN01 | SG01 | GROUP |
| Functional currency | VND | SGD | Không thay đồng tiền chức năng pháp nhân |
| Group presentation currency | USD | USD | USD |
| Local chart of accounts | COA-VN | COA-SG | Group COA |
| Fiscal calendar | CAL-VN | CAL-SG | CAL-GROUP |
| Tax/localization profile | Quy tắc được duyệt cho Việt Nam | Quy tắc được duyệt cho Singapore | Quy tắc hợp nhất/báo cáo tập đoàn |
| Rate type sử dụng | Theo sự kiện và chính sách | Theo sự kiện và chính sách | Theo chính sách dịch báo cáo |
| Rounding profile | Theo đồng tiền và quy định áp dụng | Theo đồng tiền và quy định áp dụng | Theo chính sách trình bày |

Mỗi pháp nhân phải có **ID pháp nhân ổn định**, địa chỉ pháp lý, múi giờ, đồng tiền chức năng, lịch tài chính, COA địa phương, tài khoản ngân hàng, hồ sơ thuế và người chịu trách nhiệm. Không suy ra cấu hình từ ngôn ngữ giao diện hoặc địa chỉ người dùng.

### 4.2. Danh mục tiền tệ

ERP cần một danh mục tiền tệ có kiểm soát, tối thiểu gồm:

- Mã ISO hoặc mã nội bộ được thống nhất.
- Tên tiền tệ và trạng thái sử dụng.
- Số chữ số thập phân cho đơn vị tiền nhỏ nhất (minor unit), theo metadata và quy tắc được phê duyệt.
- Định dạng hiển thị, ký hiệu và quy tắc nhập.
- Có cho phép dùng trong giao dịch, thanh toán, định giá hoặc báo cáo hay không.

Không mặc định mọi đồng tiền đều có hai chữ số thập phân. Một số đồng tiền dùng 0 hoặc 3 chữ số thập phân cho đơn vị nhỏ nhất; hệ thống còn có thể cần độ chính xác cao hơn cho tỷ giá và phép tính trung gian.

### 4.3. Danh mục tiền tệ phải gắn với phạm vi sử dụng

Một mã tiền tệ có thể được phép dùng cho hóa đơn nhưng không được phép dùng cho tài khoản ngân hàng hoặc giao dịch pháp nhân nhất định. Cần quy định:

| Phạm vi | Câu hỏi thiết kế |
|---|---|
| Khách hàng/nhà cung cấp | Có cho phép giao dịch bằng ngoại tệ nào? Điều kiện giá và thanh toán ra sao? |
| Ngân hàng/tiền mặt | Tài khoản giữ đồng tiền gì? Số dư được theo dõi và đối chiếu thế nào? |
| Hóa đơn/thuế | Đồng tiền chứng từ và đồng tiền kê khai theo quy định nào? |
| Hợp đồng liên công ty | Đồng tiền giao dịch chung, ngày tỷ giá và cách đối chiếu hai bên? |
| GL và báo cáo | Số tiền ghi sổ, số tiền báo cáo và phương pháp dịch? |

### 4.4. Ngày và thời điểm có ý nghĩa kế toán

Đối với mỗi giao dịch, phân biệt **document date** (ngày chứng từ), **transaction/event date** (ngày sự kiện), **accounting/posting date** (ngày ghi sổ), **tax point date** nếu áp dụng và **settlement/value date** (ngày thanh toán/giá trị ngân hàng). Các ngày có thể khác nhau và không nên gộp thành một trường.

Ví dụ, hàng nhận ngày 30/06 nhưng hóa đơn đến ngày 03/07. Hệ thống phải giữ ngày nhận, ngày hóa đơn và ngày ghi sổ; quy tắc cut-off, accrual hoặc GR/IR do kế toán phê duyệt sẽ quyết định kỳ ghi nhận tương ứng.

## 5. Thiết kế chính sách tỷ giá

### 5.1. Tách loại tỷ giá theo mục đích

| Rate type | Mục đích thường gặp | Câu hỏi cần thống nhất |
|---|---|---|
| **Spot/transaction rate** | Ghi nhận giao dịch tại ngày phát sinh | Nguồn tỷ giá, thời điểm chốt, quy tắc ngày nghỉ |
| **Contractual rate** | Giao dịch có tỷ giá được hợp đồng quy định | Hợp đồng nào được phép dùng, ai phê duyệt |
| **Bank/payment rate** | Quy đổi khi thanh toán theo tỷ giá thực tế của ngân hàng | Lấy tỷ giá từ sao kê hay chứng từ ngân hàng? |
| **Period-end closing rate** | Đánh giá lại khoản mục tiền tệ cuối kỳ | Nguồn, thời điểm, loại tài khoản được đánh giá |
| **Average rate** | Có thể dùng cho một số mục báo cáo hợp nhất theo chính sách | Kỳ lấy mẫu, cách tính trung bình và ngoại lệ |
| **Historical rate** | Một số khoản mục vốn hoặc giao dịch theo cơ sở lịch sử | Ngày gốc, nguồn và cách giữ tỷ giá lịch sử |

Không dùng một tỷ giá duy nhất cho mọi sự kiện. Tỷ giá ghi nhận ban đầu, thanh toán, đánh giá lại cuối kỳ và dịch báo cáo hợp nhất có thể khác nhau.

### 5.2. Nguồn tỷ giá và thẩm quyền

Chính sách phải xác định:

1. Nguồn dữ liệu tỷ giá được chấp thuận cho từng loại rate.
2. Người/đơn vị phê duyệt và người được phép nhập hoặc sửa tỷ giá.
3. Ngày hiệu lực, giờ chốt, múi giờ và cách xử lý ngày nghỉ.
4. Hướng yết giá: ví dụ **1 USD = 1,35 SGD** hay **1 SGD = 0,74074 USD**; không trộn hai cách.
5. Độ chính xác lưu trữ, độ chính xác hiển thị và quy tắc làm tròn số tiền quy đổi.
6. Cách xử lý tỷ giá thiếu, bất thường hoặc được cập nhật hồi tố.
7. Audit trail: nguồn, người tải/nhập, người duyệt, thời điểm, phiên bản và lý do sửa.

Không cho phép người lập hóa đơn tự nhập một tỷ giá tùy ý để làm đẹp biên lợi nhuận. Ngoại lệ tỷ giá hợp đồng phải có căn cứ, phạm vi, người duyệt và thời hạn hiệu lực.

### 5.3. Bảng tỷ giá mẫu

| Ngày hiệu lực | Cặp tiền | Rate type | Tỷ giá minh họa | Nguồn/trạng thái |
|---|---|---|---:|---|
| 10/03/2027 | USD → SGD | SPOT | 1,34000 | Nguồn được duyệt, đã phê duyệt |
| 31/03/2027 | USD → SGD | CLOSING | 1,36000 | Nguồn cuối kỳ, đã phê duyệt |
| 10/04/2027 | USD → SGD | BANK/SETTLEMENT | 1,35000 | Tỷ giá theo giao dịch thanh toán |
| 31/03/2027 | SGD → USD | GROUP-CLOSING | 0,73529 | Tỷ giá dịch số dư cuối kỳ |

Các tỷ giá ở bảng chỉ phục vụ phép tính trong bài. Cặp SGD → USD ở dòng cuối là chiều nghịch đảo xấp xỉ của 1,36 SGD/USD; trong hệ thống thật, phải dùng tỷ giá được duyệt cho đúng cặp/chiều, không tự suy ra nghịch đảo nếu chính sách hoặc nguồn tỷ giá quy định khác.

### 5.4. Quy tắc chọn tỷ giá

Thiết kế một bảng quyết định theo **pháp nhân + loại sự kiện + loại tài khoản + ngày hiệu lực + loại tiền + rate type**. Ví dụ:

| Sự kiện | VN01 | SG01 | Kiểm soát |
|---|---|---|---|
| Ghi nhận hóa đơn ngoại tệ | Spot/contract rate theo chính sách VN01 | Spot/contract rate theo chính sách SG01 | Lưu rate ID và ngày áp dụng |
| Thanh toán công nợ | Rate theo giao dịch ngân hàng/chính sách | Rate theo giao dịch ngân hàng/chính sách | Đối chiếu số tiền thực nhận/chi |
| Đánh giá lại AR/AP ngoại tệ | Closing rate tại ngày khóa sổ | Closing rate tại ngày khóa sổ | Chỉ đánh giá khoản mục thuộc phạm vi |
| Dịch báo cáo hợp nhất | Chính sách group translation | Chính sách group translation | Lưu rate set và kỳ báo cáo |

Nếu ngày giao dịch không có tỷ giá (cuối tuần/ngày nghỉ), phải định nghĩa ngày làm việc gần nhất được phép dùng, cách lưu ngày nguồn và khi nào cần phê duyệt ngoại lệ. Không tự lấy tỷ giá hiện tại cho chứng từ quá khứ.

## 6. Ghi nhận và đánh giá lại giao dịch ngoại tệ

### 6.1. Ghi nhận ban đầu

Khi một pháp nhân có đồng tiền chức năng SGD nhận hóa đơn bằng USD, ERP cần lưu số tiền USD gốc và quy đổi sang SGD theo tỷ giá phù hợp tại ngày ghi nhận theo chính sách. Giả sử SG01 nhận hóa đơn bán hàng **USD 10.000** ngày 10/03/2027; điều kiện ghi nhận doanh thu đã đáp ứng và tỷ giá được duyệt là **1 USD = 1,34 SGD**:

\[
10.000\ \text{USD} \times 1,34 = 13.400\ \text{SGD}
\]

Bút toán minh họa trong sổ SGD:

| Nợ | Có | Số tiền SGD |
|---|---|---:|
| Phải thu khách hàng (AR) | Doanh thu | 13.400,00 |

Chứng từ phải giữ USD 10.000, rate ID, ngày tỷ giá, số quy đổi SGD 13.400 và journal ID. Ví dụ giả định không xét thuế hoặc điều kiện ghi nhận phức tạp.

### 6.2. Đánh giá lại cuối kỳ khoản mục tiền tệ

Nếu khoản phải thu USD 10.000 còn mở tại ngày 31/03/2027 và chính sách yêu cầu đánh giá lại theo closing rate **1 USD = 1,36 SGD**, giá trị quy đổi cuối kỳ là:

\[
10.000 \times 1,36 = 13.600\ \text{SGD}
\]

Giá trị ghi sổ trước đánh giá lại là 13.400 SGD; khoản phải thu tăng 200 SGD. Trong ví dụ, ghi nhận **lãi tỷ giá chưa thực hiện**:

| Nợ | Có | Số tiền SGD |
|---|---|---:|
| Phải thu khách hàng (AR) | Lãi tỷ giá chưa thực hiện | 200,00 |

Đây là ví dụ về khoản phải thu (tài sản tiền tệ). Với khoản phải trả (nợ phải trả), hướng tăng/giảm và lãi/lỗ sẽ đảo theo bản chất vị thế. ERP phải dùng loại tài khoản và chính sách đánh giá lại được phê duyệt, không đánh giá lại mọi số tiền có mã ngoại tệ một cách máy móc.

### 6.3. Thanh toán và chênh lệch đã thực hiện

Ngày 10/04/2027, khách trả đủ USD 10.000; tỷ giá thực tế được áp dụng theo chứng từ thanh toán là **1 USD = 1,35 SGD**. Tiền nhận quy đổi là 13.500 SGD. AR đang có giá trị ghi sổ sau đánh giá lại là 13.600 SGD, nên phát sinh **lỗ tỷ giá đã thực hiện 100 SGD**:

| Nợ | Có | Số tiền SGD |
|---|---|---:|
| Tiền/ngân hàng | | 13.500,00 |
| Lỗ tỷ giá đã thực hiện | | 100,00 |
| | Phải thu khách hàng (AR) | 13.600,00 |

Tổng ảnh hưởng tỷ giá từ ngày ghi nhận ban đầu đến ngày thu tiền trong ví dụ là **lãi ròng 100 SGD**: lãi chưa thực hiện 200 SGD cuối tháng 3, sau đó lỗ 100 SGD khi thu tiền. Khi tất toán, ERP phải xử lý đảo/ghi nhận lại khoản đánh giá lại theo cơ chế đã cấu hình, tránh để lại số dư đánh giá lại trùng.

### 6.4. Phân biệt khoản mục tiền tệ và phi tiền tệ

Không phải mọi tài sản hoặc chi phí có gốc ngoại tệ đều được đánh giá lại như AR/AP:

- **Khoản mục tiền tệ:** tiền mặt, tiền gửi, khoản phải thu/phải trả có quyền/nghĩa vụ nhận hoặc trả một số lượng tiền xác định; thường cần xem xét đánh giá lại theo chính sách cuối kỳ.
- **Khoản mục phi tiền tệ:** hàng tồn kho theo giá gốc, tài sản cố định theo mô hình giá gốc hoặc khoản trả trước hàng hóa/dịch vụ; cách xử lý phụ thuộc cơ sở đo lường và chuẩn mực áp dụng, thường không tự động đánh giá lại như số dư tiền tệ.
- **Khoản mục được đo theo giá trị hợp lý:** tỷ giá có thể được áp dụng theo ngày xác định giá trị và quy tắc tương ứng.

Danh mục tài khoản cần có thuộc tính **có/không đánh giá lại**, rate type, phương pháp và tài khoản lãi/lỗ liên quan. Kế toán phải duyệt thuộc tính này; không để nhóm kỹ thuật tự phân loại.

### 6.5. Lưu lịch sử đánh giá lại

Một lần revaluation cần lưu:

| Trường | Mục đích |
|---|---|
| Revaluation run ID | Phân biệt các lần đánh giá và lần đảo/re-run |
| Legal entity, ledger, period | Xác định pháp nhân, sổ và kỳ |
| Tài khoản/đối tượng tiền tệ | AR, AP, ngân hàng hoặc khoản mục được duyệt |
| Currency và số dư ngoại tệ | Giữ số lượng tiền gốc |
| Carrying amount trước đánh giá | Số dư chức năng trước revaluation |
| Rate type, rate ID, effective date | Chứng minh tỷ giá được sử dụng |
| Giá trị sau đánh giá và chênh lệch | Có thể tái tính từ số ngoại tệ × tỷ giá |
| Journal/reversal reference | Truy vết bút toán và đảo ở kỳ tiếp theo nếu chính sách yêu cầu |
| Người chạy, người duyệt | Tách nhiệm vụ và lưu vết kiểm soát |

## 7. Dịch báo cáo pháp nhân sang đồng tiền tập đoàn

### 7.1. Phân biệt remeasurement và translation

Hai công việc thường bị nhầm:

- **Remeasurement/đánh giá lại trong sổ pháp nhân:** xác định giá trị khoản mục ngoại tệ trong đồng tiền chức năng của chính pháp nhân và ghi nhận chênh lệch theo chính sách kế toán.
- **Translation/dịch báo cáo để hợp nhất:** chuyển báo cáo của pháp nhân từ đồng tiền chức năng sang đồng tiền trình bày của tập đoàn.

Ví dụ, SG01 đã ghi sổ bằng SGD. Việc dịch báo cáo SGD sang USD phục vụ hợp nhất không phải là việc ghi lại hóa đơn USD trong sổ SG01. Hai bước có mục tiêu, tỷ giá và nơi ghi nhận khác nhau.

### 7.2. Chính sách dịch báo cáo tập đoàn

Tập đoàn cần thống nhất theo chuẩn mực và chính sách được áp dụng, tối thiểu:

| Nhóm số liệu | Cách dịch thường gặp trong mô hình báo cáo hợp nhất | Cần phê duyệt |
|---|---|---|
| Tài sản và nợ phải trả | Tỷ giá cuối kỳ | Nguồn, ngày chốt, loại số dư |
| Doanh thu và chi phí | Tỷ giá tại ngày giao dịch; có thể dùng tỷ giá bình quân nếu đại diện hợp lý cho kỳ | Phạm vi dùng average, phương pháp tính và ngoại lệ |
| Vốn góp và một số khoản mục vốn | Tỷ giá lịch sử theo chính sách | Ngày gốc và nguồn tỷ giá |
| Chênh lệch do dịch báo cáo | Hạch toán theo quy định/chính sách áp dụng, thường theo dõi trong khoản mục chênh lệch chuyển đổi vốn chủ sở hữu khi phù hợp | Tài khoản, kỳ và báo cáo |

Đây là **mô hình phổ biến để thảo luận**, không thay thế việc xác định đồng tiền chức năng, chuẩn mực báo cáo và phương pháp dịch cho từng tình huống. Không dùng một tỷ giá bình quân tùy tiện cho mọi tài sản, nợ và vốn.

### 7.3. Ví dụ dịch một số dư

Giả sử tại ngày 31/03/2028, SG01 có số dư tiền gửi **SGD 100.000**. Tỷ giá closing được duyệt là **1 SGD = 0,73529 USD**:

\[
100.000\ \text{SGD} \times 0,73529 = 73.529\ \text{USD}
\]

Đây là giá trị quy đổi của **một dòng số dư** để minh họa. Không thể lấy chênh lệch giữa hai ngày của riêng dòng tiền để kết luận tổng chênh lệch chuyển đổi của tập đoàn; cần dịch toàn bộ tài sản, nợ, thu nhập, chi phí và vốn theo chính sách rồi xác định phần chênh lệch tổng thể.

### 7.4. Bộ tỷ giá hợp nhất và khóa kỳ

Mỗi kỳ hợp nhất nên có một **group rate set** đã được phê duyệt, gắn với:

- Kỳ báo cáo tập đoàn và ngày chốt.
- Tỷ giá closing cho từng cặp tiền.
- Tỷ giá bình quân hoặc tỷ giá giao dịch cho các dòng kết quả theo chính sách.
- Tỷ giá lịch sử cho các khoản mục vốn cần thiết.
- Nguồn, người phê duyệt, thời điểm tải và phiên bản.
- Quy tắc xử lý pháp nhân có đồng tiền chức năng khác với đồng tiền địa phương nếu có.

Sau khi khóa rate set, thay đổi tỷ giá phải có quy trình mở lại, lý do, người duyệt và đánh giá tác động tới báo cáo đã phát hành.

## 8. Thiết kế quy tắc làm tròn nhất quán

### 8.1. Bốn lớp độ chính xác

| Lớp | Ý nghĩa | Ví dụ |
|---|---|---|
| **Độ chính xác dữ liệu gốc** | Số lượng, giá đơn vị, tỷ giá và tỷ lệ thuế được lưu | Tỷ giá 1,34567; số lượng 2,375 kg nếu quy trình cho phép |
| **Độ chính xác tính toán trung gian** | Số chữ số giữ trong phép nhân/chia trước khi làm tròn kết quả | Không cắt tỷ giá còn 1,35 quá sớm |
| **Độ chính xác ghi sổ/đơn vị tiền nhỏ nhất** | Số tiền được post theo đồng tiền và quy tắc kế toán/thuế | SGD/USD thường 2 chữ số thập phân; VND trong ví dụ ghi theo đồng nguyên |
| **Độ chính xác hiển thị** | Số chữ số người dùng nhìn thấy trên màn hình/báo cáo | Có thể hiển thị 2 số dù hệ thống lưu tỷ giá nhiều hơn |

Không đồng nhất **định dạng hiển thị** với **độ chính xác lưu trữ**. Tỷ giá hiển thị 1,35 có thể được lưu 1,34567; nếu dùng giá trị hiển thị để tính, sai lệch có thể tăng theo số lượng giao dịch.

### 8.2. Quy tắc làm tròn cần quyết định

Chính sách phải xác định:

1. Phương pháp làm tròn: half-up, half-even hoặc quy tắc được pháp luật/chính sách yêu cầu.
2. Thời điểm làm tròn: theo dòng, theo tổng chứng từ, theo dòng thuế, theo từng lần quy đổi hay khi post.
3. Độ chính xác của đơn giá, tỷ lệ chiết khấu, tỷ lệ thuế, tỷ giá và số tiền.
4. Cách phân bổ chênh lệch làm tròn giữa các dòng khi cần đảm bảo tổng chứng từ khớp.
5. Tài khoản/đối tượng xử lý residual nhỏ, giới hạn cho phép và cấp phê duyệt.
6. Cách xử lý số lượng thập phân, đơn vị quy đổi, giá vốn và phân bổ chi phí.

### 8.3. Ví dụ chênh lệch do làm tròn thuế theo dòng hay theo tổng

Giả sử hóa đơn SGD có **3 dòng**, mỗi dòng **0,05 SGD**, thuế minh họa **9%**. Bỏ qua các quy định cụ thể về thuế, so sánh hai cách:

**Cách A – tính và làm tròn thuế từng dòng đến 2 chữ số:**

- Thuế mỗi dòng = 0,05 × 9% = 0,0045 SGD.
- Làm tròn mỗi dòng đến cent theo quy tắc half-up = 0,00 SGD.
- Tổng thuế = 0,00 SGD.

**Cách B – cộng giá trị dòng rồi tính thuế ở cấp hóa đơn:**

- Tổng trước thuế = 3 × 0,05 = 0,15 SGD.
- Thuế = 0,15 × 9% = 0,0135 SGD.
- Làm tròn đến 2 chữ số = 0,01 SGD.

Chênh lệch giữa hai cách là **0,01 SGD**. ERP phải dùng cách phù hợp quy định thuế và chính sách được phê duyệt; không tự chọn cách có lợi cho số tổng. Kết quả làm tròn phải được nhất quán giữa hóa đơn, sổ phụ và GL.

### 8.4. Ví dụ tỷ giá bị cắt sớm

Một khoản **USD 1.000** quy đổi sang SGD:

- Dùng tỷ giá lưu đầy đủ 1,34567: 1.000 × 1,34567 = 1.345,67 SGD.
- Nếu cắt sớm tỷ giá thành 1,35: 1.000 × 1,35 = 1.350,00 SGD.
- Chênh lệch = **4,33 SGD**.

Độ chính xác tỷ giá và thời điểm làm tròn cần được khóa trong cấu hình, không để mỗi phân hệ tự xử lý. Nếu có nhiều phép tính nối tiếp, nên giữ precision trung gian theo chính sách rồi chỉ làm tròn ở điểm ghi nhận quy định.

### 8.5. Xử lý chênh lệch làm tròn

Một residual nhỏ có thể xuất hiện khi tổng số dòng được làm tròn khác với tổng tính một lần. Nếu cần phân bổ, quy tắc phải xác định:

- Dòng nào nhận phần chênh lệch và theo tiêu chí nào.
- Không làm thay đổi giá trị/thuế dòng vượt chính sách.
- Ghi nhận được nguồn gốc, giá trị trước/sau và lý do.
- Ngưỡng nào được tự động xử lý, ngưỡng nào cần phê duyệt.
- Cách đối soát giữa chứng từ, subledger, GL và báo cáo thuế.

Không dùng một bút toán “rounding plug” không có căn cứ để che chênh lệch dữ liệu hoặc tỷ giá.

## 9. Thiết kế lịch tài chính cho hai pháp nhân

### 9.1. Thành phần của fiscal calendar

Một lịch tài chính cần quy định:

- Ngày bắt đầu/kết thúc năm tài chính.
- Các kỳ tháng/quý/năm hoặc kỳ 4-4-5 nếu áp dụng.
- Kỳ điều chỉnh (adjustment period) nếu có và mục đích sử dụng.
- Ngày cuối kỳ, ngày khóa ghi sổ và thời hạn nhận chứng từ.
- Lịch nghỉ, múi giờ, cut-off và xử lý giao dịch sát nửa đêm.
- Kỳ thuế/báo cáo địa phương nếu khác kỳ kế toán.
- Quy tắc mở lại kỳ, phê duyệt, audit trail và báo cáo tác động.

**Posting date** quyết định kỳ kế toán trong nhiều ERP, nhưng cần xét ngày chứng từ, ngày sự kiện và ngày thuế riêng. Không được tùy tiện đổi ngày ghi sổ để đưa giao dịch vào kỳ mong muốn.

### 9.2. Ví dụ lịch địa phương và lịch tập đoàn

| Mốc | VN01 – lịch Jan–Dec | SG01 – lịch Apr–Mar | Group – lịch Jan–Dec |
|---|---|---|---|
| 15/05/2027 | FY2027 / P05 | FY2027/28 / P02 | FY2027 / P05 |
| 31/03/2028 | FY2028 / P03 | FY2027/28 / P12 | FY2028 / P03 |
| 01/04/2028 | FY2028 / P04 | FY2028/29 / P01 | FY2028 / P04 |
| 31/12/2028 | FY2028 / P12 | FY2028/29 / P09 | FY2028 / P12 |

Mục tiêu là giữ được **kỳ địa phương của SG01** và vẫn ánh xạ được số liệu theo kỳ tập đoàn. Một báo cáo tháng 5/2027 của tập đoàn không được nhầm thành kỳ P02 của SG01 mà thiếu thông tin năm tài chính; mã kỳ nên chứa lịch/ledger để không trùng nhãn.

### 9.3. Kỳ địa phương và kỳ hợp nhất không phải một

Một giao dịch SG01 phát sinh ngày 15/05/2027 thuộc kỳ địa phương P02 và kỳ tập đoàn P05 trong ví dụ. Khi hợp nhất, tập đoàn cần quy tắc:

1. Xác định ngày nghiệp vụ và ngày ghi sổ hợp lệ ở SG01.
2. Xác định kỳ địa phương mà giao dịch được post.
3. Ánh xạ ngày/kỳ vào kỳ báo cáo tập đoàn.
4. Dùng rate set của kỳ hợp nhất theo loại số liệu.
5. Kiểm tra cut-off và các giao dịch điều chỉnh cuối kỳ.

Nếu lịch tài chính hai bên khác nhau, phải xác định cách xử lý giao dịch giữa ngày khóa của một pháp nhân và ngày khóa tập đoàn; không tự bỏ hoặc dồn giao dịch sang kỳ khác.

### 9.4. Khóa kỳ và mở lại kỳ

Quy trình close có thể gồm:

- Hoàn tất xử lý hóa đơn, nhận/xuất, thanh toán và batch tích hợp.
- Đối soát ngân hàng, kho, AR/AP, GR/IR, tài sản và GL.
- Chạy đánh giá lại ngoại tệ theo rate set đã duyệt.
- Hoàn tất accrual, phân bổ, intercompany và điều chỉnh cuối kỳ.
- Xác nhận subledger–GL, báo cáo địa phương và gói hợp nhất.
- Khóa kỳ; hạn chế ghi sổ sau ngày khóa.

Mở lại kỳ cần lý do, người yêu cầu, người duyệt, phạm vi tài khoản, đánh giá ảnh hưởng tới báo cáo đã nộp và log. Nếu không thể mở kỳ đã khóa theo chính sách, xử lý điều chỉnh ở kỳ sau theo hướng dẫn được phê duyệt.

## 10. Giao dịch liên công ty giữa hai pháp nhân

### 10.1. Một giao dịch, hai sổ pháp nhân

Khi VN01 cung cấp hàng hóa/dịch vụ cho SG01, bên bán ghi khoản phải thu và doanh thu; bên mua ghi khoản phải trả và chi phí/tài sản theo chính sách. Hai pháp nhân có thể dùng cùng **đồng tiền giao dịch USD** nhưng ghi sổ bằng hai đồng tiền chức năng khác nhau.

Ví dụ giả định: ngày 15/05/2027, VN01 lập hóa đơn liên công ty cho SG01 **USD 10.000**. Tỷ giá giao dịch được hai bên/nhóm tài chính phê duyệt:

- VN01: 1 USD = **25.000 VND**.
- SG01: 1 USD = **1,34 SGD**.

Ghi nhận ban đầu:

| Pháp nhân | Sổ địa phương | Số tiền gốc |
|---|---|---|
| VN01 – bên bán | Nợ phải thu liên công ty 250.000.000 VND / Có doanh thu liên công ty 250.000.000 VND | USD 10.000 |
| SG01 – bên mua | Nợ chi phí/tài sản phù hợp 13.400 SGD / Có phải trả liên công ty 13.400 SGD | USD 10.000 |

Đây là ví dụ đơn giản, chưa xét thuế, định giá chuyển nhượng, điều kiện ghi nhận doanh thu/chi phí hoặc loại giao dịch. Các yếu tố đó phải được xử lý theo chính sách và quy định áp dụng.

### 10.2. Đối soát liên công ty phải dùng cả tiền giao dịch và tiền chức năng

Hai bên cần khớp:

- Cùng **intercompany transaction ID**, số hóa đơn và pháp nhân đối tác.
- Cùng đồng tiền giao dịch, số tiền gốc USD 10.000, ngày hóa đơn và điều kiện thanh toán.
- Cùng số lượng, giá, mã hàng/dịch vụ, thuế và kỳ phát sinh nếu có.
- Số dư phải thu/phải trả theo đồng tiền chức năng sau tỷ giá riêng của từng bên.
- Chênh lệch do tỷ giá, ngày ghi nhận, phí ngân hàng, thuế hoặc cut-off có mã và người xử lý.

Không đòi hỏi số tiền VND và SGD phải bằng nhau về trị số; phải so sánh **số tiền gốc cùng đồng tiền giao dịch** và quy đổi theo từng sổ.

### 10.3. Đánh giá lại và hợp nhất

Giả sử cuối kỳ tỷ giá được duyệt là:

- USD/VND: **1 USD = 25.200 VND**.
- USD/SGD: **1 USD = 1,36 SGD**.

VN01 có khoản phải thu USD 10.000 được đánh giá thành 252.000.000 VND, tăng 2.000.000 VND so với giá trị ban đầu. SG01 có khoản phải trả USD 10.000 được đánh giá thành 13.600 SGD, tăng 200 SGD so với giá trị ban đầu. Theo góc nhìn riêng của hai pháp nhân, đây là các chênh lệch tỷ giá theo chính sách kế toán của từng bên.

Khi dịch sang USD theo các tỷ giá cuối kỳ tương ứng:

- VN01: 252.000.000 VND / 25.200 = **USD 10.000** phải thu.
- SG01: 13.600 SGD / 1,36 = **USD 10.000** phải trả.

Trong ví dụ lý tưởng này, số dư liên công ty khớp ở đồng tiền giao dịch và khi dịch sang USD. Thực tế có thể có sai lệch do ngày chốt khác nhau, tỷ giá không cùng nguồn, phí, khoản thanh toán một phần hoặc ghi nhận không cùng kỳ. Cần đối soát trước hợp nhất; không dùng bút toán loại trừ để che sai lệch giữa hai sổ.

### 10.4. Chính sách liên công ty cần thiết kế

| Thành phần | Quy tắc cần chốt |
|---|---|
| Partner/legal entity mapping | Mỗi pháp nhân có mã đối tác liên công ty tương ứng; không nhầm với khách hàng bên ngoài. |
| Transaction currency | Đồng tiền hóa đơn/hợp đồng chung và cách xử lý khi hai bên khác loại tiền. |
| Rate source/date | Nguồn, loại tỷ giá, ngày áp dụng; xử lý ngày nghỉ và chứng từ đến lệch thời điểm. |
| Intercompany ID | Khóa chung trên chứng từ bán/mua và các lần điều chỉnh/thanh toán. |
| Transfer pricing/tax | Giá, hồ sơ, thuế và trách nhiệm phê duyệt theo quy định liên quan. |
| Cut-off | Thời điểm hai bên ghi nhận, hàng đi đường, hóa đơn đến sau kỳ và giao dịch đang mở. |
| Reconciliation/elimination | Đối chiếu AR/AP, doanh thu/chi phí nội bộ, lãi chưa thực hiện nếu áp dụng và bút toán loại trừ hợp nhất. |
| Dispute handling | Chủ xử lý chênh lệch, thời hạn, bằng chứng và cấp leo thang. |

Việc loại trừ giao dịch liên công ty trong báo cáo hợp nhất là bước riêng ở cấp tập đoàn. Không xóa giao dịch khỏi sổ pháp nhân; phải giữ dữ liệu gốc để phục vụ báo cáo địa phương, kiểm toán và đối chiếu.

## 11. Thiết kế bộ quy tắc dùng chung và ngoại lệ địa phương

Nhiều pháp nhân thường dùng một template ERP chung, nhưng mỗi pháp nhân vẫn có cấu hình khác nhau. Nên phân biệt **quy tắc tập đoàn**, **tham số pháp nhân**, và **ngoại lệ địa phương được duyệt**.

| Nhóm | Dùng chung ở cấp tập đoàn | Cấu hình riêng theo pháp nhân |
|---|---|---|
| Danh mục tiền tệ | Mã ISO, độ chính xác chuẩn, rate type | Đồng tiền chức năng, tiền được phép giao dịch |
| Tỷ giá | Nguồn được chấp thuận, nguyên tắc phê duyệt | Lịch tải, loại tỷ giá áp dụng, ngoại lệ được duyệt |
| Làm tròn | Nguyên tắc precision và quản lý residual | Minor unit, quy tắc thuế/hoá đơn theo địa phương |
| Lịch tài chính | Quy tắc ánh xạ kỳ hợp nhất | Ngày bắt đầu năm, kỳ, ngày nghỉ và close |
| Kế toán | Group COA, chuẩn mapping báo cáo | Local COA, tài khoản thuế, tài khoản chênh lệch tỷ giá |
| Intercompany | ID đối tác, quy tắc matching và elimination | Đồng tiền ghi sổ, tỷ giá và cut-off của pháp nhân |
| Quyền | Nguyên tắc SoD và vai trò nền | Vai trò theo tổ chức, giới hạn pháp nhân và người duyệt |
| Báo cáo | Định nghĩa KPI và group reporting package | Báo cáo pháp định/thuế, định dạng và kỳ địa phương |

### 11.1. Nguyên tắc kế thừa cấu hình

Một cấu hình nên có phạm vi hiệu lực rõ: group → country/region → legal entity → ledger → account/transaction type. Khi có xung đột, phải biết quy tắc nào được ưu tiên và ai được quyền thay đổi. Không nên để cùng một tỷ giá hoặc lịch kỳ được định nghĩa lặp ở nhiều tầng mà không biết giá trị nào đang có hiệu lực.

### 11.2. Ngoại lệ địa phương phải có chủ và lý do

Ví dụ, VN01 dùng VND không có phần thập phân cho số tiền ghi sổ theo cấu hình giả định; SG01 dùng SGD hai chữ số thập phân. Ngoại lệ không chỉ là con số precision mà còn gồm cách tính thuế, ngày chứng từ, báo cáo, chứng từ điện tử và thời hạn nộp theo quy định. Mỗi ngoại lệ cần:

- Yêu cầu hoặc căn cứ địa phương được xác nhận.
- Pháp nhân và loại giao dịch bị ảnh hưởng.
- Người chịu trách nhiệm nghiệp vụ/pháp lý/kế toán.
- Cấu hình, phiên bản và ca thử tương ứng.
- Ngày hiệu lực, lịch rà soát và phương án khi quy định thay đổi.

Không dùng một ngoại lệ địa phương để âm thầm làm thay đổi báo cáo tập đoàn hoặc kết quả pháp nhân khác.

## 12. Quy trình thiết kế và phê duyệt quy tắc

### 12.1. Trình tự đề xuất

1. **Khảo sát pháp nhân:** xác định đồng tiền chức năng, cơ sở báo cáo, pháp nhân, COA, lịch và hệ thống ngân hàng/thuế.
2. **Thu thập yêu cầu:** phỏng vấn kế toán địa phương, group controller, thuế, treasury, kiểm toán, CNTT và chủ quy trình.
3. **Lập policy matrix:** tỷ giá theo sự kiện, precision, rounding, fiscal calendar, intercompany và consolidation.
4. **Phân tích chênh lệch sản phẩm:** kiểm tra ERP có hỗ trợ nhiều đồng tiền, rate set, lịch riêng, nhiều ledger và ánh xạ kỳ hay không.
5. **Thiết kế và mô phỏng:** dùng dữ liệu mẫu, tính tay độc lập, xác nhận bút toán và báo cáo.
6. **Phê duyệt:** kế toán trưởng từng pháp nhân và group controller/nhà tài trợ theo phân quyền ký quy tắc.
7. **Cấu hình và kiểm soát phiên bản:** gắn legal entity, ledger, currency, rate source, rounding profile, calendar ID và effective date.
8. **SIT/UAT:** kiểm thử giao dịch thường, tỷ giá biến động, kỳ khác nhau, intercompany, residual và lỗi dữ liệu.
9. **Migration/cutover:** tải số dư ngoại tệ, tỷ giá lịch sử cần thiết, số dư đánh giá lại, kỳ mở và trạng thái khóa.
10. **Vận hành:** giám sát tải tỷ giá, close checklist, đối soát, mở kỳ, thay đổi chính sách và hỗ trợ.

### 12.2. Mẫu policy matrix

| Policy ID | Phạm vi | Quy tắc | Nguồn/owner | Hiệu lực/phiên bản | Test liên quan |
|---|---|---|---|---|---|
| CUR-01 | VN01 | Functional VND; group USD | Group finance + kế toán VN | [ngày/version] | CUR-T01 |
| CUR-02 | SG01 | Functional SGD; group USD | Group finance + kế toán SG | [ngày/version] | CUR-T02 |
| FX-01 | Giao dịch ngoại tệ | Spot/contract theo loại giao dịch | Treasury/kế toán | [ngày/version] | FX-T01 |
| FX-02 | AR/AP cuối kỳ | Closing rate theo rate set duyệt | Group controller | [ngày/version] | FX-T02 |
| RND-01 | VND/SGD/USD | Minor unit và rounding mode theo profile được duyệt | Kế toán + tax | [ngày/version] | RND-T01 |
| CAL-01 | VN01 | Jan–Dec, period 01–12 | Kế toán VN | [ngày/version] | CAL-T01 |
| CAL-02 | SG01 | Apr–Mar, period 01–12 | Kế toán SG | [ngày/version] | CAL-T02 |
| CAL-03 | GROUP | Jan–Dec, map theo ngày/kỳ | Group controller | [ngày/version] | CAL-T03 |

Các trường trong ngoặc vuông phải được điền từ quyết định thực tế; không để placeholder trong cấu hình production.

### 12.3. Quản lý thay đổi tỷ giá và lịch

Thay đổi tỷ giá, nguồn, cách làm tròn hoặc lịch kỳ có thể ảnh hưởng báo cáo đã phát hành. Quy trình thay đổi cần có yêu cầu, lý do, đánh giá tác động, ngày hiệu lực, người duyệt, phiên bản, test hồi quy và kế hoạch thông báo. Đặc biệt không sửa tỷ giá lịch sử hoặc kỳ đã khóa mà không lưu audit trail và đánh giá báo cáo liên quan.

## 13. Kiểm thử SIT/UAT cho hai pháp nhân

Không nên chỉ kiểm thử một hóa đơn ngoại tệ. Bộ test phải bao phủ **hai đồng tiền chức năng, đồng tiền giao dịch, tỷ giá, làm tròn, lịch kỳ, intercompany và báo cáo hợp nhất**.

### 13.1. Ma trận test đề xuất

| Test ID | Pháp nhân/phạm vi | Tình huống | Kết quả cần chứng minh |
|---|---|---|---|
| CUR-T01 | VN01 | Hóa đơn VND nội địa | Không quy đổi không cần thiết; số tiền ghi sổ đúng precision VND. |
| CUR-T02 | SG01 | Hóa đơn USD | Giữ USD gốc, rate ID/ngày và số quy đổi SGD đúng. |
| FX-T01 | SG01 | Hóa đơn USD, sau đó thanh toán với tỷ giá khác | Phân biệt số ghi nhận ban đầu và realized FX; AR tất toán đúng. |
| FX-T02 | VN01/SG01 | AR/AP ngoại tệ còn mở cuối kỳ | Revaluation theo closing rate, journal và reversal theo chính sách. |
| FX-T03 | GROUP | Dịch báo cáo SGD/VND sang USD | Áp đúng rate set theo loại số liệu và kỳ hợp nhất. |
| RND-T01 | SG01 | Ba dòng có thuế làm phát sinh residual | Thuế dòng/tổng và residual theo policy; hóa đơn khớp GL. |
| RND-T02 | VN01 | Giá trị quy đổi ngoại tệ có phần lẻ | Đúng precision VND và tài khoản rounding nếu được duyệt. |
| CAL-T01 | VN01 | Giao dịch ngày 31/12 và 01/01 | Đúng kỳ địa phương, khóa kỳ và cut-off. |
| CAL-T02 | SG01 | Giao dịch 31/03 và 01/04 | Đúng P12/P01 và năm tài chính tương ứng. |
| CAL-T03 | GROUP | Giao dịch 15/05/2027 ở hai pháp nhân | VN01 P05, SG01 P02, GROUP P05 theo ví dụ. |
| IC-T01 | VN01 ↔ SG01 | Hóa đơn liên công ty USD 10.000 | Hai bên có cùng transaction ID/amount gốc, local currency amounts theo tỷ giá riêng. |
| IC-T02 | VN01 ↔ SG01 | Một bên ghi nhận trễ hoặc thanh toán một phần | Chênh lệch được nhận diện, có chủ xử lý và không loại trừ sai. |
| CLOSE-T01 | Cả hai | Close kỳ với AR/AP ngoại tệ và batch tích hợp | Hoàn tất đối soát, revaluation, khóa kỳ đúng quyền. |

### 13.2. Một test case đầy đủ phải lưu gì?

- Test ID, policy/requirement ID, legal entity và ledger.
- Ngày chứng từ, ngày sự kiện, posting date, fiscal period.
- Transaction currency, functional currency, group currency.
- Số tiền gốc, rate type, rate ID, rate, số tiền quy đổi trước/sau làm tròn.
- Build ERP, cấu hình, rounding profile, fiscal calendar và rate set.
- Bút toán Nợ/Có, sổ phụ, số dư trước/sau và kết quả đối soát.
- Kết quả expected/actual, log, defect, retest và người xác nhận.

### 13.3. Tiêu chí nghiệm thu minh họa

1. Mọi giao dịch trong bộ test được ghi bằng đúng đồng tiền chức năng của pháp nhân và giữ nguyên số tiền/đồng tiền giao dịch gốc.
2. Tỷ giá được chọn đúng loại, nguồn, ngày hiệu lực và phiên bản; không tự dùng tỷ giá hiện tại cho chứng từ quá khứ.
3. Revaluation chỉ áp dụng cho loại khoản mục được duyệt; số dư ngoại tệ × closing rate tái tính được và bút toán cân.
4. Làm tròn thống nhất theo currency profile; hóa đơn, thuế, sổ phụ và GL khớp theo cách được duyệt.
5. Giao dịch thuộc đúng fiscal period địa phương và group period; khóa/mở kỳ có quyền và audit trail.
6. Intercompany matching theo ID, đối tác và đồng tiền gốc; chênh lệch có nguyên nhân, không bị che bởi elimination.
7. Báo cáo hợp nhất dùng đúng rate set và có thể tái lập từ dữ liệu pháp nhân.

Các tiêu chí này là khung kiểm thử. Ngưỡng cụ thể, loại tài khoản, phương pháp dịch và điều kiện thuế phải được chủ kế toán/pháp lý phê duyệt cho dự án.

## 14. Di chuyển dữ liệu ngoại tệ và kỳ mở khi cutover

### 14.1. Không chỉ tải số dư quy đổi

Đối với AR/AP ngoại tệ còn mở, chỉ tải số tiền SGD/VND đã quy đổi có thể làm mất thông tin cần để thanh toán và đánh giá lại. Tùy phạm vi lưu trữ và thiết kế ERP, dữ liệu migration nên giữ:

- Pháp nhân, ledger, khách hàng/nhà cung cấp và tài khoản liên quan.
- Chứng từ gốc, số hóa đơn, ngày chứng từ, ngày ghi sổ, kỳ, hạn thanh toán.
- Số tiền và đồng tiền giao dịch gốc còn mở.
- Số tiền ghi sổ theo đồng tiền chức năng tại thời điểm cutover.
- Tỷ giá ban đầu, rate type, ngày áp dụng và nguồn nếu cần truy vết.
- Lần đánh giá lại cuối cùng, bút toán liên quan và trạng thái đã/đảo theo chính sách.
- Số tiền đã thanh toán/đối trừ, phần còn mở và liên kết giao dịch ngân hàng.
- Mã cũ–mã mới, pháp nhân đối ứng liên công ty và trạng thái xử lý.

Đối với số dư GL, phải phân biệt số dư tài khoản kiểm soát với chi tiết subledger. Không tải AR/AP chi tiết rồi lại tải cùng số dư kiểm soát theo cách làm **nhân đôi số dư**. Chiến lược nạp phải nêu rõ thành phần nào tạo số dư GL, thành phần nào chỉ tạo chi tiết đối tượng và cách đối soát.

### 14.2. Dữ liệu tỷ giá và lịch sử cần giữ

| Dữ liệu | Lý do cần giữ |
|---|---|
| Danh mục tiền tệ và precision | Giữ đúng số chữ số, đơn vị tiền nhỏ nhất và định dạng. |
| Tỷ giá theo ngày/loại | Tái lập giao dịch lịch sử, đánh giá lại và báo cáo. |
| Rate source, approval, version | Chứng minh tỷ giá nào được dùng và ai duyệt. |
| Fiscal calendar và period mapping | Xác định giao dịch thuộc kỳ pháp nhân và kỳ tập đoàn. |
| Rounding profile và phiên bản | Tái tính hóa đơn, thuế, quy đổi và residual. |
| Group rate set | Tái lập báo cáo hợp nhất theo kỳ đã khóa. |
| Số dư ngoại tệ và số tiền chức năng | Đối chiếu open item và xử lý settlement tiếp theo. |

Không nhất thiết phải nạp mọi bảng tỷ giá lịch sử vào ERP mới nếu hệ thống lưu trữ cũ vẫn là kho tra cứu được kiểm soát. Nhưng phải xác định **nguồn tra cứu có thể truy cập, thời hạn lưu, quyền và khả năng tái lập báo cáo**; không được bỏ dữ liệu cần cho giao dịch mở.

### 14.3. Trình tự cutover theo pháp nhân

1. **Chốt phạm vi:** VN01, SG01, group ledger/reporting, đồng tiền và kỳ đang mở.
2. **Đóng/đánh dấu giao dịch nguồn:** xác định thời điểm ngừng nhập, batch đang chạy và giao dịch đang chờ.
3. **Trích xuất snapshot:** số dư, open item, tiền gốc, functional amount, tỷ giá, ngày và kỳ.
4. **Chuẩn hóa và mapping:** legal entity, tài khoản, currency code, partner, period, rate type và rounding.
5. **Tải dữ liệu vào môi trường kiểm thử:** chạy migration rehearsal ít nhất theo phạm vi rủi ro và khối lượng đã thống nhất.
6. **Đối soát riêng từng pháp nhân:** số lượng open item, số tiền gốc theo từng đồng tiền, local amount, AR/AP/GL, tồn và số dư ngân hàng.
7. **Đối soát liên công ty:** hai bên khớp ID, currency, amount gốc, ngày, kỳ và trạng thái thanh toán.
8. **Đối soát báo cáo tập đoàn:** dùng rate set, lịch mapping và phương pháp dịch được duyệt.
9. **Phê duyệt go/no-go:** kế toán hai pháp nhân, group controller, CNTT và ban chỉ đạo xác nhận phần trách nhiệm.
10. **Chuyển đổi production và giám sát:** theo dõi các giao dịch đầu tiên, batch tỷ giá, kỳ ghi sổ, cảnh báo và chênh lệch.

### 14.4. Tiêu chí dừng chuyển đổi

Không nên go-live khi còn:

- Số dư ngoại tệ mở không có số tiền gốc hoặc không giải thích được local carrying amount.
- Tỷ giá/precision không rõ khiến hóa đơn hoặc open item tái tính sai.
- Kỳ tài chính pháp nhân bị ánh xạ nhầm hoặc kỳ đã khóa vẫn cho post trái quyền.
- Chênh lệch AR/AP, ngân hàng, GL hoặc intercompany trọng yếu chưa giải thích.
- Số dư bị nạp trùng giữa subledger và GL.
- Báo cáo hợp nhất không thể tái lập bằng rate set và mapping đã duyệt.

Một sai lệch nhỏ có thể được xử lý theo ngưỡng và thẩm quyền đã phê duyệt; nhưng không được tự coi chênh lệch là “làm tròn” nếu chưa chứng minh nguyên nhân.

## 15. Quản trị vận hành sau go-live

### 15.1. Các kiểm soát định kỳ

| Tần suất | Kiểm soát | Chủ trách nhiệm |
|---|---|---|
| Hằng ngày/ngày làm việc | Kiểm tra tải tỷ giá, lỗi đồng bộ ngân hàng, giao dịch ngoại tệ không có rate hợp lệ | Treasury/CNTT, kế toán |
| Hằng ngày | Theo dõi giao dịch bị chặn do kỳ khóa, tiền tệ không hợp lệ hoặc mapping thiếu | Kế toán vận hành |
| Cuối kỳ | Đánh giá lại AR/AP và khoản mục tiền tệ thuộc phạm vi | Kế toán pháp nhân |
| Cuối kỳ | Đối soát sổ phụ–GL, ngân hàng, GR/IR và residual làm tròn | Kế toán trưởng/chủ sổ |
| Cuối kỳ | Chốt rate set hợp nhất và dịch báo cáo | Group controller |
| Hằng tháng/quý | Đối soát intercompany, giao dịch và số dư hai chiều | Kế toán hai pháp nhân |
| Khi thay đổi | Kiểm tra thay đổi nguồn tỷ giá, precision, lịch hoặc quy định địa phương | Finance, tax, IT change control |

### 15.2. Chỉ số theo dõi

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ giao dịch ngoại tệ có rate ID hợp lệ | Giao dịch có rate source/type/date hợp lệ / tổng giao dịch ngoại tệ | Kiểm soát nguồn tỷ giá. |
| Số giao dịch dùng tỷ giá thủ công | Đếm theo pháp nhân, user, lý do và giá trị | Phát hiện ngoại lệ hoặc lạm dụng. |
| Chênh lệch revaluation chưa giải thích | Chênh giữa số tính lại và bút toán theo khoản mục/kỳ | Chất lượng đánh giá lại. |
| Residual làm tròn vượt ngưỡng | Số lượng/giá trị khoản vượt ngưỡng | Phát hiện sai precision hoặc cấu hình không nhất quán. |
| Số giao dịch post sai kỳ | Đếm theo pháp nhân, posting date và fiscal period | Kiểm soát close và calendar mapping. |
| Intercompany mismatch | Số dư/giao dịch chưa khớp theo ID và currency gốc | Chất lượng phối hợp hai pháp nhân. |
| Tỷ lệ báo cáo hợp nhất được nộp đúng hạn | Gói báo cáo đạt checklist đúng deadline / tổng gói | Hiệu quả quy trình close. |
| Số lần mở lại kỳ | Đếm theo lý do, tài khoản, người duyệt và tác động | Kỷ luật khóa sổ. |

Không chỉ nhìn tổng số lỗi. Một giao dịch có giá trị lớn dùng tỷ giá sai hoặc ghi sai kỳ có thể quan trọng hơn nhiều lỗi định dạng nhỏ. Dashboard nên hiển thị cả số lượng, giá trị, pháp nhân, mức độ và tuổi tồn đọng.

### 15.3. Runbook khi có bất thường

Khi phát hiện tỷ giá sai, kỳ sai hoặc chênh lệch làm tròn:

1. Xác định pháp nhân, ledger, chứng từ, rate ID/period và phiên bản cấu hình.
2. Khoanh vùng giao dịch bị ảnh hưởng và thời gian có hiệu lực.
3. Tạm dừng job hoặc thao tác có thể tạo thêm sai lệch nếu cần, theo thẩm quyền.
4. Đối chiếu nguồn tỷ giá, số tiền gốc, phép tính, bút toán và báo cáo.
5. Đề xuất sửa/đảo/ghi nhận điều chỉnh theo chính sách; người có thẩm quyền duyệt.
6. Chạy lại phép tính/đối soát ở môi trường thử nếu thay đổi cấu hình.
7. Lưu defect, nguyên nhân, hành động, kết quả retest và báo cáo bị ảnh hưởng.

Không sửa trực tiếp số tiền đã ghi sổ hoặc thay tỷ giá lịch sử mà không có chứng từ điều chỉnh và audit trail.

## 16. Tình huống tổng hợp cho hai pháp nhân

**Toàn bộ dữ liệu dưới đây là giả định.** Northstar Group dùng USD làm đồng tiền báo cáo. VN01 có functional currency VND và năm tài chính Jan–Dec; SG01 có functional currency SGD và năm tài chính Apr–Mar. Group calendar là Jan–Dec.

Ngày 15/05/2027, VN01 lập hóa đơn liên công ty cho SG01 **USD 10.000**. Tỷ giá ban đầu: 25.000 VND/USD ở VN01 và 1,34 SGD/USD ở SG01. Cuối kỳ 31/05/2027, tỷ giá closing được duyệt là 25.200 VND/USD và 1,36 SGD/USD. SG01 thanh toán USD 10.000 vào ngày 10/06/2027 với tỷ giá thực tế 1,35 SGD/USD.

### 16.1. Xác định kỳ

| Ngày/sự kiện | VN01 | SG01 | Group |
|---|---|---|---|
| Hóa đơn 15/05/2027 | FY2027/P05 | FY2027/28/P02 | FY2027/P05 |
| Đánh giá cuối tháng 31/05/2027 | FY2027/P05 | FY2027/28/P02 | FY2027/P05 |
| Thanh toán 10/06/2027 | FY2027/P06 | FY2027/28/P03 | FY2027/P06 |

Đây là ánh xạ theo ví dụ lịch đã định nghĩa. Cần kiểm tra ngày ghi sổ thực tế, cut-off và kỳ đã mở của từng ledger.

### 16.2. Ghi nhận ban đầu

| Pháp nhân | Tính quy đổi | Số ghi sổ chức năng |
|---|---|---:|
| VN01 | USD 10.000 × 25.000 | **250.000.000 VND** phải thu |
| SG01 | USD 10.000 × 1,34 | **13.400 SGD** phải trả |

Hai bên vẫn lưu **USD 10.000** làm số tiền giao dịch gốc và cùng intercompany ID.

### 16.3. Đánh giá lại cuối tháng

VN01:

\[
10.000\ \text{USD} \times 25.200 = 252.000.000\ \text{VND}
\]

Phải thu tăng 2.000.000 VND; theo ví dụ khoản phải thu, đây là lãi tỷ giá chưa thực hiện.

SG01:

\[
10.000\ \text{USD} \times 1,36 = 13.600\ \text{SGD}
\]

Phải trả tăng 200 SGD; theo ví dụ khoản phải trả, đây là lỗ tỷ giá chưa thực hiện.

Sau khi dịch hai số dư sang USD bằng closing rate tương ứng:

- VN01: 252.000.000 / 25.200 = **USD 10.000**.
- SG01: 13.600 / 1,36 = **USD 10.000**.

Hai số dư đối ứng khớp trong giả định. Nếu hai bên dùng ngày/tỷ giá khác hoặc một bên chưa ghi nhận, chênh lệch phải vào danh sách intercompany mismatch trước khi loại trừ hợp nhất.

### 16.4. Thanh toán ngày 10/06

SG01 trả USD 10.000 với tỷ giá thanh toán 1,35 SGD/USD, tức **13.500 SGD**. Nếu khoản phải trả đang có carrying amount 13.600 SGD sau revaluation cuối tháng, thanh toán làm phát sinh **lãi tỷ giá đã thực hiện 100 SGD** cho bên mua trong ví dụ này (nghĩa vụ phải trả giảm từ 13.600 xuống 13.500 SGD). Bút toán minh họa:

| Nợ | Có | Số tiền SGD |
|---|---|---:|
| Phải trả liên công ty | | 13.600,00 |
| | Tiền/ngân hàng | 13.500,00 |
| | Lãi tỷ giá đã thực hiện | 100,00 |

VN01 cần đối chiếu ngày nhận tiền và tỷ giá áp dụng cho khoản phải thu theo chứng từ ngân hàng. Nếu khoản phải thu được tất toán ở tỷ giá khác, chênh lệch của bên bán có thể không bằng trị số với bên mua trong sổ chức năng; hai bên phải đối chiếu USD gốc và chứng từ thanh toán.

### 16.5. Những gì người học cần kết luận

1. VN01 và SG01 ghi cùng giao dịch USD 10.000 nhưng số tiền chức năng khác nhau.
2. Mỗi bên dùng tỷ giá và đồng tiền chức năng của mình; rate ID, ngày và nguồn phải lưu.
3. Đánh giá lại cuối kỳ áp dụng cho khoản mục tiền tệ còn mở theo chính sách.
4. Kỳ địa phương của SG01 khác kỳ VN01 và group; cần ánh xạ theo ngày và lịch.
5. Thanh toán phát sinh chênh lệch đã thực hiện; phải xử lý đúng số dư sau revaluation.
6. Báo cáo hợp nhất dùng rate set riêng; đối chiếu intercompany phải làm trước elimination.

## 17. Sai lầm thường gặp và cách phòng tránh

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng một currency cho mọi mục đích | Mất số tiền gốc hoặc sai báo cáo pháp nhân | Tách transaction, functional và presentation currency. |
| Coi đồng tiền địa phương luôn là functional currency | Có thể xác định sai cơ sở kế toán | Để kế toán/chuẩn mực xác định functional currency từng pháp nhân. |
| Dùng một tỷ giá cho mọi sự kiện | Sai initial recognition, settlement hoặc revaluation | Rate type theo sự kiện, tài khoản và ngày hiệu lực. |
| Chỉ lưu tỷ giá hiển thị đã làm tròn | Sai số tiền quy đổi và tích lũy residual | Lưu precision đủ cao, tách display precision. |
| Đánh giá lại mọi tài khoản có ngoại tệ | Ghi sai khoản mục phi tiền tệ hoặc khoản không thuộc phạm vi | Phân loại account và chính sách revaluation do kế toán duyệt. |
| Không xử lý đảo/reversal của revaluation | Lãi/lỗ tỷ giá bị ghi trùng kỳ sau | Kiểm thử revaluation run, reversal và settlement. |
| Làm tròn mỗi phân hệ một kiểu | Hóa đơn, thuế, subledger và GL lệch nhau | Dùng rounding profile và quy tắc thống nhất, test residual. |
| Dùng lịch VN cho SG01 hoặc group | Ghi sai kỳ, close và báo cáo | Calendar riêng, period mapping và test ngày biên. |
| Sửa tỷ giá hoặc kỳ đã khóa không có log | Mất dấu kiểm toán, thay đổi báo cáo | Workflow phê duyệt, effective date, audit trail. |
| Đối soát intercompany chỉ bằng số VND/SGD | Hai bên có trị số khác nhau dù cùng USD gốc | Match ID và transaction currency trước, rồi kiểm tra local amounts. |
| Loại trừ hợp nhất để che chênh lệch | Sai lệch giao dịch nguồn còn tồn tại | Reconcile hai bên trước elimination, giữ hồ sơ chênh lệch. |
| Migration chỉ tải functional amount | Không thể settlement/revalue open item chính xác | Giữ transaction currency, original rate, local carrying amount và ID. |

## 18. Bài tập tự thực hành

**Tình huống giả định:** Tập đoàn Orion có hai pháp nhân:

- **OR-VN:** functional currency VND, fiscal year Jan–Dec.
- **OR-SG:** functional currency SGD, fiscal year Apr–Mar.
- **Group reporting currency:** USD, fiscal year Jan–Dec.

Ngày 20/08/2027, OR-SG nhận hóa đơn dịch vụ từ nhà cung cấp bằng USD **20.000**. Tỷ giá ghi nhận được duyệt là **1 USD = 1,33 SGD**. Tới ngày 30/09/2027, hóa đơn vẫn chưa thanh toán; closing rate là **1 USD = 1,35 SGD**. Ngày 15/10/2027, OR-SG thanh toán đủ USD 20.000 theo tỷ giá ngân hàng **1 USD = 1,34 SGD**.

Một hóa đơn khác có ba dòng, mỗi dòng **0,05 SGD**, thuế mô phỏng 9%. Giả định quy tắc lab so sánh làm tròn thuế theo dòng và theo tổng hóa đơn đến 2 chữ số bằng half-up. Không có khoản giảm trừ khác.

**Yêu cầu:**

1. Xác định kỳ địa phương của OR-SG và kỳ tập đoàn cho ngày 20/08, 30/09 và 15/10/2027.
2. Tính số tiền ghi nhận ban đầu bằng SGD, số dư sau revaluation ngày 30/09 và chênh lệch tỷ giá chưa thực hiện.
3. Tính số tiền SGD thanh toán ngày 15/10 và chênh lệch đã thực hiện so với carrying amount sau revaluation.
4. Xác định số thuế làm tròn theo từng dòng và theo tổng hóa đơn; nêu phần chênh.
5. Liệt kê ít nhất sáu bằng chứng phải lưu để kiểm tra lại kết quả.
6. Nếu hóa đơn còn mở được chuyển sang ERP mới khi cutover, nêu các trường dữ liệu cần giữ.

### 18.1. Gợi ý tự đối chiếu

**Kỳ tài chính:** OR-SG bắt đầu FY2027/28 từ tháng 04/2027. Ngày 20/08 và 30/09 thuộc kỳ địa phương P05 và P06 tương ứng; 15/10 thuộc P07. Group theo năm dương lịch: cả ba ngày lần lượt thuộc P08, P09 và P10 năm 2027. Cần xác nhận lịch chi tiết trong cấu hình thực tế.

**Ghi nhận ban đầu:**

\[
20.000 \times 1,33 = 26.600\ \text{SGD}
\]

**Đánh giá lại ngày 30/09:**

\[
20.000 \times 1,35 = 27.000\ \text{SGD}
\]

Phải trả tăng **400 SGD** so với carrying amount ban đầu; với khoản phải trả, trong giả định này là lỗ tỷ giá chưa thực hiện.

**Thanh toán ngày 15/10:**

\[
20.000 \times 1,34 = 26.800\ \text{SGD}
\]

So với carrying amount 27.000 SGD, khoản phải trả được tất toán thấp hơn 200 SGD; phát sinh **lãi tỷ giá đã thực hiện 200 SGD**. Cần xử lý khoản đánh giá lại theo cơ chế reversal/settlement của ERP, không để cùng một chênh lệch ghi hai lần.

**Thuế làm tròn:**

- Theo dòng: mỗi dòng 0,05 × 9% = 0,0045 SGD; half-up đến 2 chữ số = 0,00 SGD; tổng ba dòng = **0,00 SGD**.
- Theo tổng: 0,15 × 9% = 0,0135 SGD; half-up đến 2 chữ số = **0,01 SGD**.
- Chênh lệch = **0,01 SGD**. Cách được dùng thực tế phải theo quy định và chính sách thuế được phê duyệt.

**Bằng chứng:** invoice USD gốc; rate ID/nguồn/ngày; journal ban đầu; closing rate và revaluation run; journal/reversal; chứng từ ngân hàng và settlement rate; fiscal calendar/period mapping; rounding profile; kết quả đối soát AP–GL.

**Migration:** giữ legal entity/ledger, nhà cung cấp, invoice ID, USD gốc còn mở, SGD carrying amount, ngày hóa đơn/ngày ghi sổ/kỳ, original rate và rate ID, revaluation balance/run, số đã thanh toán, hạn thanh toán, mã cũ–mới và liên kết journal. Không chỉ nạp 27.000 SGD mà bỏ mất USD 20.000 gốc.

## 19. Checklist nghiệm thu thiết kế hai pháp nhân

- [ ] Đã xác định legal entity, functional currency, local ledger và group presentation currency cho từng pháp nhân.
- [ ] Danh mục tiền tệ có minor unit, precision, định dạng và phạm vi sử dụng được duyệt.
- [ ] Rate type, nguồn, ngày hiệu lực, chiều yết giá, precision và thẩm quyền sửa được quy định.
- [ ] Giao dịch lưu tiền tệ gốc, tỷ giá, rate ID, số tiền chức năng và dấu vết quy đổi.
- [ ] Quy tắc initial recognition, settlement, revaluation và group translation được phân biệt.
- [ ] Account được phân loại có/không đánh giá lại; tài khoản lãi/lỗ và reversal được kế toán duyệt.
- [ ] Rounding profile nêu rõ method, level, timing, precision và residual handling.
- [ ] VN01 và SG01 có fiscal calendar, kỳ địa phương, ngày cut-off và workflow mở/khóa riêng.
- [ ] Group calendar có mapping ngày/kỳ và group rate set cho từng kỳ.
- [ ] Intercompany có ID chung, đồng tiền giao dịch, đối soát hai chiều, xử lý FX và elimination.
- [ ] Migration giữ open items, số tiền gốc, functional carrying amount, tỷ giá và kỳ.
- [ ] SIT/UAT bao gồm tỷ giá biến động, rounding, ngày biên kỳ, intercompany và revaluation/settlement.
- [ ] Báo cáo subledger–GL và group reporting có thể tái lập từ dữ liệu và rate set đã duyệt.
- [ ] Người chịu trách nhiệm ở từng pháp nhân và group controller đã ký chính sách, kết quả thử và rủi ro còn lại.
- [ ] Runbook close, xử lý tỷ giá sai, residual, mở kỳ và hỗ trợ sau go-live đã sẵn sàng.

**Kết quả cần đạt:** hai pháp nhân có thể giao dịch và ghi sổ theo đồng tiền chức năng, dùng tỷ giá và quy tắc làm tròn nhất quán, đóng kỳ theo lịch riêng, đồng thời cung cấp dữ liệu đúng cho báo cáo hợp nhất. Mỗi con số quy đổi phải truy được về tiền tệ gốc, tỷ giá, ngày hiệu lực, pháp nhân, kỳ và chính sách đã được phê duyệt.
