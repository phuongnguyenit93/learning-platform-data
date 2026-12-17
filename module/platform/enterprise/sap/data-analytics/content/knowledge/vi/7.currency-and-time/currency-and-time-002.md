# Chọn loại tỷ giá và ngày quy đổi cho chỉ tiêu

> **Trọng tâm bài học:** chọn loại tỷ giá và vai trò ngày để một chỉ tiêu SAP trả đúng câu hỏi nghiệp vụ, đồng thời truy được bản tỷ giá tạo ra từng dòng tiền. **Nguyên tắc cốt lõi:** tách số đã ghi nguồn khỏi số tính lại, giữ nguyên tập chứng từ khi so chính sách và chỉ chứng nhận tổng đầy đủ khi mọi dòng được xử lý đúng hợp đồng.

## Mục tiêu học tập

1. Phân biệt số tiền đã ghi nhận với số tính lại theo chính sách báo cáo hoặc kế hoạch.
2. Đặc tả loại tỷ giá, vai trò ngày, tiền đích, phiên bản tỷ giá và tầng chịu trách nhiệm quy đổi.
3. Tính và đối chiếu kết quả nhiều chính sách trên cùng tập chứng từ, giải thích chênh lệch theo dòng.
4. Thiết kế kiểm thử sát ngày hiệu lực, thiếu tỷ giá, số âm và sửa tỷ giá hồi tố.
5. Lập hồ sơ nghiệm thu phân biệt kết quả kiểm chứng fixture với quan sát runtime SAP.

Một báo cáo hiển thị đúng đơn vị tiền tệ vẫn có thể sai ý nghĩa: cùng 2.000 USD, người dùng nhìn thấy 50 triệu, 51 triệu hoặc 51,2 triệu VND vì mỗi kết quả trả lời một câu hỏi khác nhau. Công việc của người xây dựng sản phẩm dữ liệu SAP không dừng ở việc làm phép nhân; cần chỉ ra **đang quy đổi số tiền nào, theo chính sách nào, vào ngày nào và bằng bộ tỷ giá nào**.

Bài này hướng dẫn chọn, đặc tả và kiểm chứng chính sách tỷ giá cho một chỉ tiêu phân tích. Những chính sách trong ví dụ là giả lập để học, không phải quy định kế toán hoặc khuyến nghị chọn tỷ giá cho một doanh nghiệp cụ thể.

## 1. Bắt đầu bằng câu hỏi mà chỉ tiêu phải trả lời

Giả sử bộ phận phân tích cần báo cáo doanh số đã ghi nhận theo VND. Trước khi chọn loại tỷ giá, hãy hỏi người sở hữu chỉ tiêu muốn nhìn một trong các cách sau:

| Câu hỏi nghiệp vụ | Cơ sở số tiền phù hợp để xem xét | Điều không được tự suy ra |
| --- | --- | --- |
| Hệ thống nguồn đã ghi sổ bao nhiêu VND? | Số tiền theo đồng tiền tương ứng đã được lưu trên chứng từ hoặc sổ nguồn | Không tự quy đổi lại từ USD bằng bảng tỷ giá hiện tại rồi gọi đó là số đã ghi sổ |
| Giao dịch được so sánh theo một chính sách tỷ giá chung sẽ có giá trị bao nhiêu? | Số tiền nguyên tệ và chính sách quy đổi báo cáo đã được phê duyệt | Không coi kết quả tính lại là thay thế cho số đã ghi sổ |
| Nếu dùng bộ tỷ giá kế hoạch, doanh số thực tế tương đương bao nhiêu? | Thực tế nguyên tệ được quy đổi bằng bộ tỷ giá kế hoạch chỉ định | Không đổi cả khối lượng thực tế sang kế hoạch hoặc đổi ngầm phiên bản kế hoạch |
| Tại ngày chốt, giá trị ngoại tệ được trình bày theo chính sách nào? | Chỉ tiêu, thời điểm chốt và phương pháp quy đổi dành riêng cho mục đích đó | Không áp cùng một chính sách cho mọi khoản mục chỉ vì cùng hiển thị VND |
| Biến động do kinh doanh hay do tỷ giá? | Ít nhất hai kết quả được tính trên cùng tập dữ liệu nhưng khác cơ sở tỷ giá | Không dùng hai tổng khác phạm vi để kết luận tác động tỷ giá |

Tên “doanh số VND” là chưa đủ. Hai chỉ tiêu sau cần hai mã hoặc ít nhất hai mô tả phân biệt:

- `PostedAmountVND`: số tiền VND đã được ghi nhận ở nguồn, theo phạm vi nguồn được xác định.
- `RevenueVNDAtPolicy`: số tiền nguyên tệ được tính lại theo chính sách quy đổi báo cáo.

Nếu doanh nghiệp đã có số tiền theo đồng tiền công ty hoặc đồng tiền tập đoàn trong nguồn, cần kiểm tra đúng loại tiền, sổ, công ty và ngữ nghĩa của cột đó. Đừng mặc định cứ có cột tiền VND thì đó là mọi loại “giá trị báo cáo VND” cần dùng.

**Quyết định quan trọng đầu tiên không phải là M hay một mã khác, mà là lấy số đã ghi nhận hay tạo một số quy đổi phân tích mới.**

## 2. Phân biệt sáu thành phần thường bị gộp thành “tỷ giá”

### 2.1. Tiền nguồn và tiền đích

Một cột số tiền phải đi với mã tiền của nó. Cặp quy đổi `USD → VND` khác `VND → USD`. Mã tiền đích không chỉ là một nhãn định dạng gắn sau phép tính.

Trong mô hình phân tích, giữ được quan hệ:

```text
Số tiền nguồn + mã tiền nguồn
    → Chính sách quy đổi + tiền đích
    → Số tiền đích + mã tiền đích + trạng thái quy đổi
```

Trước khi quy đổi, không cộng 1.000 USD với 500 EUR thành “1.500” rồi áp một tỷ giá. Nếu một nhóm dữ liệu có chung tiền nguồn, tiền đích, ngày quy đổi, loại tỷ giá và mọi điều kiện quy đổi khác, việc gom nhóm có thể được xem xét cùng chính sách làm tròn. Nếu những yếu tố đó khác nhau, gom nhóm trước sẽ làm mất dữ kiện cần chọn đúng tỷ giá.

### 2.2. Loại tỷ giá

Loại tỷ giá phân biệt các bộ tỷ giá phục vụ mục đích khác nhau. Với cùng cặp tiền và cùng ngày, có thể có nhiều tỷ giá hợp lệ theo các loại khác nhau.

Trong tài liệu S/4HANA về tỷ giá cho ghi sổ và thanh toán, SAP mô tả loại `M` là average rate. Tuy nhiên, điều đó **không chứng minh M trong mọi mô hình là bình quân tháng do báo cáo tự tính**, cũng không chứng minh mọi chỉ tiêu phân tích phải dùng M. Cần kiểm tra cấu hình và ý nghĩa của loại tỷ giá thực tế tại hệ thống triển khai. [SAP Help: Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/8c01d153c9684608e10000000a174cb4.html)

Một mã tùy biến có thể dành cho kế hoạch hoặc một mục đích nội bộ. Chỉ được dùng khi có định nghĩa và người phê duyệt. Không đoán “B là Budget” từ chữ cái; tên mã trong hệ thống có thể đã mang một nghĩa khác.

### 2.3. Ngày quy đổi

Ngày quy đổi là ngày dùng để chọn tỷ giá. Nó có thể lấy từ một trường trên từng dòng hoặc là một tham số chung cho toàn báo cáo.

Đây là **vai trò ngày**, không nhất thiết là ngày người dùng mở trang. Một giao dịch có thể có ngày chứng từ, ngày ghi sổ, ngày thanh toán, ngày tỷ giá được xác định tại nguồn và nhiều dấu thời gian kỹ thuật khác nhau.

### 2.4. Ngày bắt đầu hiệu lực của bản ghi tỷ giá

Ngày quy đổi yêu cầu và ngày hiệu lực của bản ghi tỷ giá được chọn không nhất thiết bằng nhau. Tỷ giá có thể bắt đầu có hiệu lực từ ngày 01 và vẫn áp dụng cho ngày 02, nếu chính sách và cơ chế tra cứu cho phép.

Trong bài thực hành dưới đây, quy tắc giả lập được chốt rõ: chọn bản ghi có `ValidFrom` gần nhất nhưng không lớn hơn ngày quy đổi, trong đúng cặp tiền và đúng loại. Đây là quy tắc của bộ dữ liệu học tập, không phải chỉ thị tự viết một phép join thay thế toàn bộ cơ chế quy đổi SAP.

### 2.5. Phiên bản và thời điểm lấy bảng tỷ giá

Hai lần chạy cùng ngày quy đổi vẫn có thể khác kết quả nếu tỷ giá quá khứ đã được điều chỉnh và báo cáo đọc dữ liệu tỷ giá hiện hành. Ngày hiệu lực cho biết tỷ giá áp dụng cho ngày nào; nó không tự cho biết báo cáo đã đọc phiên bản tỷ giá nào.

Cần lưu dấu vết phù hợp với yêu cầu tái lập: thời điểm đọc/nạp bảng tỷ giá, định danh bộ tỷ giá nếu có, nguồn hệ thống và chính sách xử lý thay đổi hồi tố. Không gắn nhãn “đã khóa tỷ giá” nếu thực tế chỉ lưu một tham số ngày.

### 2.6. Quy tắc kỹ thuật kèm theo

Một số tiền không chỉ phụ thuộc vào giá trị tỷ giá hiển thị. Còn phải xét chiều yết giá, hệ số quy đổi, thang số tiền và cách làm tròn theo kiểu dữ liệu/mô hình.

Bài này dùng tỷ giá trực tiếp “số VND cho một đơn vị tiền nguồn”, hệ số 1:1 và số tiền đã ở dạng nghiệp vụ. Với dữ liệu thực tế, phải dùng cơ chế được hỗ trợ của sản phẩm và kiểm thử các yếu tố này. Không lấy một giá trị thô từ bảng kỹ thuật rồi nhân trực tiếp mà chưa hiểu ngữ nghĩa lưu trữ.

## 3. Chọn loại tỷ giá bằng một hợp đồng đo lường

### 3.1. Những quyết định phải được ghi thành văn bản

Một hợp đồng quy đổi tối thiểu cần trả lời được các mục sau:

| Thuộc tính | Câu hỏi cần chốt | Ví dụ của một quyết định có thể kiểm thử |
| --- | --- | --- |
| Chỉ tiêu và mục đích | Muốn tái hiện nguồn hay mô phỏng một chính sách khác? | Doanh số nguyên tệ tính lại theo tỷ giá báo cáo |
| Số tiền nguồn | Cột nào, có dấu hay không, đã quy đổi chưa? | `SignedTransactionAmount`, giữ dấu âm |
| Tiền nguồn | Mã tiền lấy từ đâu? | `TransactionCurrency` trên cùng dòng |
| Tiền đích | Cố định hay tham số? | VND, không cho đổi trong phiên bản chỉ tiêu này |
| Loại tỷ giá | Mã nào và có ý nghĩa gì tại hệ thống này? | M theo chính sách báo cáo đã duyệt |
| Ngày quy đổi | Trường dòng hay ngày chung? | `PostingDate` trên từng dòng |
| Kỳ lựa chọn dữ liệu | Dùng trường ngày nào để chọn giao dịch? | Tháng 01/2027 theo `PostingDate` |
| Nguồn và phiên bản tỷ giá | Đọc từ hệ thống/bộ dữ liệu nào? | Bộ giả lập FX-V1 đã đóng cho bài học |
| Cách chọn bản ghi | Hiệu lực, hướng quy đổi, fallback thế nào? | Chọn gần nhất không sau ngày yêu cầu; không mượn loại khác |
| Độ hạt và làm tròn | Tính từng dòng hay nhóm tương đương nào? | Từng dòng; bài mẫu có kết quả VND nguyên |
| Thiếu tỷ giá | Chặn, null hay xuất một phần có cảnh báo? | Chặn chứng nhận tổng đầy đủ nếu có dòng không đổi được |
| Quyền và đối chiếu | Ai được xem những dòng nào? | Tổng chỉ lấy các dòng người dùng được phép đọc |

Hợp đồng phải có chủ sở hữu nghiệp vụ, người chịu trách nhiệm dữ liệu và phiên bản. Một thay đổi từ ngày chứng từ sang ngày ghi sổ là thay đổi định nghĩa chỉ tiêu, không phải chỉ là sửa màu hoặc vị trí bộ lọc.

### 3.2. Ba câu hỏi trước khi chọn một mã cụ thể

1. **Chính sách này giải quyết mục đích nào?** Báo cáo thực tế, kế hoạch, so sánh theo tỷ giá cố định hoặc một yêu cầu chốt số riêng.
2. **Bộ tỷ giá nào đã được duyệt cho mục đích đó?** Kiểm tra mã tại đúng hệ thống, không lấy mã từ tài liệu của môi trường khác.
3. **Làm thế nào chứng minh đúng bộ tỷ giá đã được dùng?** Cần dữ liệu kiểm thử mà kết quả giữa các loại khác nhau, không chỉ kiểm tra màn hình đang hiển thị một mã.

Một kiểm thử chỉ dùng VND → VND không chứng minh lựa chọn loại tỷ giá hoạt động. Để kiểm tra, phải có ít nhất một tiền nguồn khác tiền đích và hai bộ tỷ giá cho ra kết quả khác nhau.

### 3.3. Không đồng nhất các khái niệm giữa sản phẩm

Ở nguồn S/4HANA hoặc ABAP CDS, người thiết kế có thể làm việc với mã exchange rate type như `M`. Ở mô hình SAC dùng bảng quy đổi riêng, cần xét thêm thuộc tính rate type, category hoặc rate version theo khả năng mô hình. **Không mặc định một nhãn Average/Closing trong SAC là cùng một trường và tự động ánh xạ sang mã M của nguồn SAP.**

Ví dụ, “Actual tại tỷ giá Plan-2027” cần giữ nguyên dữ liệu actual nhưng chọn bộ tỷ giá kế hoạch chỉ định. Nếu chỉ đổi version của dữ liệu hoặc để bộ tỷ giá generic tự áp dụng ngoài ý muốn, sản phẩm có thể trả đúng định dạng nhưng sai câu hỏi kinh doanh.

## 4. Chọn ngày quy đổi mà không làm sai kỳ báo cáo

### 4.1. Một dòng có thể mang nhiều ngày đúng

| Ngày | Vai trò có thể có | Rủi ro nếu dùng thay cho ngày đã chốt |
| --- | --- | --- |
| Ngày chứng từ | Ngày trên hồ sơ/chứng từ nghiệp vụ | Giao dịch ghi sổ tháng sau có thể lấy tỷ giá tháng trước |
| Ngày ghi sổ | Ngày ghi nhận vào kỳ ở nguồn | Không tự bằng ngày tỷ giá đã dùng khi chứng từ được hạch toán |
| Ngày tỷ giá/translation date của nguồn, nếu được cung cấp | Dấu vết của việc xác định tỷ giá tại nguồn | Phải xác minh ý nghĩa trường và mức chứng từ/dòng; không chọn chỉ vì tên giống |
| Ngày thanh toán | Ngày một sự kiện thanh toán diễn ra | Không thay cho ngày doanh thu nếu chỉ tiêu không phải chỉ tiêu thanh toán |
| Ngày chốt báo cáo | Ngày cố định cho một chính sách trình bày | Có thể làm toàn bộ kỳ dùng tỷ giá cuối kỳ thay vì theo giao dịch |
| Ngày chạy hoặc nạp dữ liệu | Thời điểm kỹ thuật | Làm báo cáo cũ đổi số mỗi lần refresh dù chứng từ không đổi |

Không có một lựa chọn luôn đúng cho cả bảng. Quy tắc phải đi từ mục đích chỉ tiêu và dữ liệu nguồn đã được xác minh.

### 4.2. Tách ngày lọc và ngày tỷ giá

Xét chứng từ lập ngày 31/12 nhưng ghi sổ ngày 02/01. Một báo cáo chọn tháng 01 theo ngày ghi sổ vẫn có thể được thiết kế dùng tỷ giá theo ngày chứng từ. Khi đó:

- Nó **thuộc tập giao dịch tháng 01** vì ngày ghi sổ là 02/01.
- Nó **tra tỷ giá tháng 12** nếu hợp đồng quy đổi chọn ngày chứng từ 31/12.

Đó không tự là lỗi. Lỗi là không mô tả hoặc không thực hiện đúng chính sách đã chốt.

Một bài kiểm thử tốt giữ nguyên tập dòng và chỉ đổi vai trò ngày tỷ giá. Nếu đồng thời đổi trường lọc kỳ, số chênh lệch sẽ lẫn thay đổi phạm vi giao dịch với thay đổi tỷ giá.

### 4.3. Ngày cố định phải thật sự cố định

Nếu báo cáo được phát hành “theo tỷ giá ngày 03/01/2027”, cần truyền đúng ngày đó từ đầu đến cuối: truy vấn, mô hình, story và xuất dữ liệu. Không thay bằng ngày hiện tại ở một tầng.

Nếu mục đích là “theo tỷ giá hiện hành”, có thể dùng ngày động nhưng cần hiển thị ngày hiệu lực thực tế và thời điểm lấy tỷ giá. Khi người dùng mở lại báo cáo sau một ngày, sự thay đổi phải là hành vi dự kiến có thể giải thích.

### 4.4. Ngày tỷ giá không sửa được định nghĩa số dư

Đổi ngày quy đổi của các dòng không tự tạo ra một số dư tại ngày chốt. Muốn phân tích số dư còn mở tại một thời điểm, trước hết phải xác định tập khoản mục, diễn biến thanh toán và trạng thái tại ngày đó. Sau đó mới áp chính sách quy đổi thích hợp.

Không dùng tổng các phát sinh tháng 01 rồi đổi theo tỷ giá cuối tháng và đặt tên “công nợ cuối tháng” nếu chưa xây dựng được chỉ tiêu số dư đúng.

## 5. Ví dụ hoàn chỉnh: một tập chứng từ, năm con số khác nhau

Toàn bộ công ty, khóa dòng, số tiền, mã chính sách và tỷ giá dưới đây là dữ liệu học tập giả lập. Mốc tháng 01/2027 chỉ là thời gian của tình huống. Không phải tỷ giá thị trường, tỷ giá pháp lý hay dữ liệu SAP có sẵn.

### 5.1. Phạm vi chung

- Công ty giả lập `A100`, đồng tiền công ty VND.
- Chỉ tiêu nguồn: doanh số có dấu ở cấp dòng chứng từ, gồm điều chỉnh âm.
- Người dùng `U-A100` được xem toàn bộ năm dòng trong bảng; không có công ty khác trong phạm vi bài.
- Báo cáo chọn các dòng có ngày ghi sổ trong `[2027-01-01, 2027-02-01)`.
- Bản dữ liệu chứng từ đã chốt là `DOC-V1`.
- Bản tỷ giá giả lập đã chốt là `FX-V1`; không thay đổi giữa các ca so sánh.
- Bảng chứng từ sử dụng số tiền nghiệp vụ, không phải giá trị thô bị dịch dấu thập phân.
- Mọi phép đổi trong mẫu là trực tiếp sang VND, hệ số 1:1. VND → VND giữ nguyên giá trị và được đánh dấu `IDENTITY`, không cần một dòng tỷ giá tự đổi tiền vào chính nó.
- Các kết quả đều nguyên VND; bài không dùng sai số làm tròn để giải thích bất kỳ chênh lệch nào.

### 5.2. Dữ liệu chứng từ

Dấu chấm trong bảng số là dấu phân cách hàng nghìn. Số tiền âm biểu diễn dòng điều chỉnh giảm trong phạm vi giả lập.

| Dòng | Ngày chứng từ | Ngày ghi sổ | Số tiền nguyên tệ có dấu | Tiền nguồn | VND đã ghi nhận ở nguồn | Vào báo cáo tháng 01? |
| --- | --- | --- | ---: | --- | ---: | --- |
| L1 | 2026-12-28 | 2026-12-30 | 1.000 | USD | 25.100.000 | Không |
| L2 | 2026-12-31 | 2027-01-02 | 2.000 | USD | 51.200.000 | Có |
| L3 | 2026-12-31 | 2027-01-02 | -200 | USD | -5.120.000 | Có |
| L4 | 2027-01-02 | 2027-01-02 | 500 | EUR | 13.900.000 | Có |
| L5 | 2026-12-31 | 2027-01-02 | 10.000.000 | VND | 10.000.000 | Có |

Theo tình huống, L2 và L3 đã được nguồn ghi nhận với cơ sở tương đương 25.600 VND/USD; đây là dữ kiện của chứng từ giả lập, không cần và không được ép bằng tỷ giá M của bảng báo cáo. Bài không suy ra lý do pháp lý hoặc cấu hình hạch toán đã tạo ra mức 25.600. Khi điều tra hệ thống thật, cần đọc bằng chứng được phép truy cập của chứng từ nguồn.

Tập dòng của báo cáo luôn là **L2, L3, L4, L5** trong tất cả năm cách tính bên dưới. L1 chỉ để kiểm tra rằng đổi ngày tỷ giá không làm đổi trường lọc kỳ.

### 5.3. Bảng tỷ giá FX-V1

Đơn vị của `Rate` là VND cho một đơn vị tiền nguồn. `ZPLN` là mã giả lập được doanh nghiệp trong tình huống định nghĩa riêng cho kế hoạch; không phải khẳng định đây là mã chuẩn SAP.

| Loại | Tiền nguồn | Tiền đích | ValidFrom | Rate | Ý nghĩa trong tình huống |
| --- | --- | --- | --- | ---: | --- |
| M | USD | VND | 2026-12-01 | 25.000 | Bộ báo cáo M của tháng 12 |
| M | USD | VND | 2027-01-01 | 25.500 | Bộ báo cáo M có hiệu lực từ 01/01 |
| M | USD | VND | 2027-01-03 | 25.700 | Mức mới từ 03/01 |
| M | EUR | VND | 2026-12-01 | 27.000 | Bộ báo cáo M của tháng 12 |
| M | EUR | VND | 2027-01-01 | 27.800 | Bộ báo cáo M có hiệu lực từ 01/01 |
| M | EUR | VND | 2027-01-03 | 28.000 | Mức mới từ 03/01 |
| ZPLN | USD | VND | 2026-12-01 | 24.000 | Kế hoạch cố định trong phạm vi mẫu |
| ZPLN | EUR | VND | 2026-12-01 | 26.000 | Kế hoạch cố định trong phạm vi mẫu |

Quy tắc tra cứu FX-V1:

1. Giữ đúng loại, tiền nguồn và tiền đích của yêu cầu.
2. Trong các bản ghi đó, lấy `ValidFrom` lớn nhất nhưng không sau ngày quy đổi.
3. Nếu không có bản ghi, trả `MISSING_RATE`, không lấy tỷ giá tương lai, không đổi sang loại khác và không lấy tỷ giá cuối bảng bất kể ngày.
4. Bộ mẫu không có tỷ giá trùng khóa, không hỗ trợ chuyển qua tiền trung gian và không dùng tỷ giá nghịch đảo. Nếu các khả năng đó cần cho hệ thống thật, phải đặc tả và kiểm thử riêng.

### 5.4. Chính sách A: tái hiện VND đã ghi nhận

Chính sách A không tra bảng FX-V1 để tính lại. Nó cộng cột VND đã ghi nhận cho bốn dòng hợp lệ:

```text
L2 + L3 + L4 + L5
= 51.200.000 - 5.120.000 + 13.900.000 + 10.000.000
= 69.980.000 VND
```

Đây là số tham chiếu nguồn trong tình huống. Nó không phải kết quả “dùng tỷ giá hiện tại”.

### 5.5. Chính sách B: M theo ngày chứng từ

| Dòng | Ngày dùng tra tỷ giá | Rate được chọn | VND tính lại |
| --- | --- | ---: | ---: |
| L2 | 2026-12-31 | 25.000 | 50.000.000 |
| L3 | 2026-12-31 | 25.000 | -5.000.000 |
| L4 | 2027-01-02 | 27.800 | 13.900.000 |
| L5 | 2026-12-31 | IDENTITY | 10.000.000 |
| Tổng | Cùng tập L2–L5 | Không có một rate chung | **68.900.000** |

L4 dùng bản ghi EUR có hiệu lực từ 01/01 vì ngày quy đổi là 02/01. Không lấy mức EUR ngày 03/01, dù bản đó nằm trong bảng cùng phiên bản.

### 5.6. Chính sách C: M theo ngày ghi sổ

| Dòng | Ngày dùng tra tỷ giá | Rate được chọn | VND tính lại |
| --- | --- | ---: | ---: |
| L2 | 2027-01-02 | 25.500 | 51.000.000 |
| L3 | 2027-01-02 | 25.500 | -5.100.000 |
| L4 | 2027-01-02 | 27.800 | 13.900.000 |
| L5 | 2027-01-02 | IDENTITY | 10.000.000 |
| Tổng | Cùng tập L2–L5 | Không có một rate chung | **69.800.000** |

Tổng C cao hơn B:

```text
Chênh lệch C - B
= 69.800.000 - 68.900.000
= 900.000 VND

Giải thích theo dòng USD:
L2:  2.000 × (25.500 - 25.000) = 1.000.000
L3:   -200 × (25.500 - 25.000) =  -100.000
Tổng tác động                           900.000
```

L4 không đổi ngày giữa hai chính sách; L5 là VND. Vì đã giữ nguyên tập dòng, có thể quy chênh lệch này cho lựa chọn ngày quy đổi trong fixture. Nếu L1 cũng bị thêm vào, lập luận sẽ không còn đúng.

### 5.7. Chính sách D: M tại ngày cố định 03/01/2027

Cả bốn dòng giữ nguyên kỳ lựa chọn và dùng cùng ngày tham chiếu 03/01:

```text
L2:  2.000 USD × 25.700 = 51.400.000 VND
L3:   -200 USD × 25.700 = -5.140.000 VND
L4:    500 EUR × 28.000 = 14.000.000 VND
L5:               VND  = 10.000.000 VND
Tổng                    = 70.260.000 VND
```

Ngày cố định không làm L1 vào phạm vi tháng 01. Nó cũng không khẳng định đây là số đã ghi nhận tại nguồn.

### 5.8. Chính sách E: ZPLN theo ngày ghi sổ

```text
L2:  2.000 USD × 24.000 = 48.000.000 VND
L3:   -200 USD × 24.000 = -4.800.000 VND
L4:    500 EUR × 26.000 = 13.000.000 VND
L5:               VND  = 10.000.000 VND
Tổng                    = 66.200.000 VND
```

Đây là actual nguyên tệ tính lại theo bộ tỷ giá kế hoạch giả lập. Không phải doanh số kế hoạch: dữ liệu L2–L5 vẫn là dữ liệu thực tế trong tình huống.

### 5.9. Bảng kết luận và cầu nối nguồn

| Chính sách | Loại/cơ sở | Ngày quy đổi | Tổng VND | Chênh so với A |
| --- | --- | --- | ---: | ---: |
| A | VND đã ghi nhận ở nguồn | Không tính lại | 69.980.000 | 0 |
| B | M | Ngày chứng từ từng dòng | 68.900.000 | -1.080.000 |
| C | M | Ngày ghi sổ từng dòng | 69.800.000 | -180.000 |
| D | M | Cố định 03/01/2027 | 70.260.000 | 280.000 |
| E | ZPLN | Ngày ghi sổ từng dòng | 66.200.000 | -3.780.000 |

Cầu nối C so với A:

- L2: 51.000.000 − 51.200.000 = **−200.000 VND**.
- L3: −5.100.000 − (−5.120.000) = **+20.000 VND**.
- L4 và L5: không chênh.
- Tổng: **−180.000 VND**.

Không giải thích −180.000 bằng “làm tròn” vì toàn bộ phép tính đang là số nguyên chính xác. Cũng không sửa rate M từ 25.500 thành 25.600 chỉ để ép báo cáo C bằng số đã ghi nguồn. Trước hết phải xác định chỉ tiêu đang cần chính sách A hay C.

### 5.10. Sản phẩm bàn giao: phiếu nghiệm thu chính sách C

Nhóm phân tích chọn C cho mục đích so sánh doanh số theo tỷ giá báo cáo, đồng thời giữ A để đối chiếu nguồn. Phiếu sau nối yêu cầu, tính toán và quyết định phát hành; đây là hồ sơ minh họa trên dữ liệu giả lập, **không phải bằng chứng đã chạy SAP**.

| Thành phần hợp đồng | Giá trị đã chốt cho phiếu C-V1 |
| --- | --- |
| Người đọc và phạm vi | U-A100, công ty A100; DOC-V1; bốn khóa L2–L5 |
| Chọn dữ liệu | PostingDate trong `[2027-01-01, 2027-02-01)`; không dùng ngày tỷ giá để lọc lại kỳ |
| Cơ sở tính | Số nguyên tệ có dấu của từng dòng; FX-V1, loại M, ngày tỷ giá = PostingDate |
| Kết quả và đơn vị | L2 51.000.000; L3 −5.100.000; L4 13.900.000; L5 10.000.000; tổng 69.800.000 VND |
| Dấu vết rate | L2/L3: USD, hiệu lực 01/01, 25.500; L4: EUR, hiệu lực 01/01, 27.800; L5: IDENTITY |
| Đối chiếu nguồn | A vẫn 69.980.000 VND; cầu nối C − A = −180.000, giải thích đầy đủ bởi L2/L3 |
| Trách nhiệm và công bố | Trong thiết kế giả lập C-V1, Datasphere tạo measure C từ nguyên tệ; SAC chỉ sử dụng số VND đó, không đổi tiếp. Giao diện/xuất dữ liệu ghi rõ M theo ngày ghi sổ, VND, DOC-V1/FX-V1 và trạng thái tổng |

Bốn lựa chọn thiết kế có lý do cụ thể:

1. **Giữ A và C thành hai measure riêng:** người đối chiếu cần số nguồn, còn người phân tích cần số tính lại; ép C bằng A sẽ xóa khác biệt chính sách đang cần giải thích.
2. **Khóa L2–L5 trước khi đổi loại/ngày tỷ giá:** như vậy cầu nối B → C bằng 900.000 chỉ đo tác động ngày quy đổi, không lẫn giao dịch L1 ngoài kỳ.
3. **Giữ ngày yêu cầu, ngày hiệu lực và FX-V1 riêng:** ngày 02/01 phải chọn rate hiệu lực 01/01; chỉ lưu chữ M hoặc một ngày không đủ phát hiện chọn rate tương lai hay sửa hồi tố.
4. **Truyền trạng thái lỗi tới tổng và giao diện:** giá trị phần đã tính không chứng minh đủ dữ liệu; một dòng GBP lỗi không được mất trong phép SUM rồi biến thành tổng chính thức.

| Cổng nghiệm thu | Given và When | Then bắt buộc trước khi ký |
| --- | --- | --- |
| Từ yêu cầu tới kết quả | Dùng C-V1, DOC-V1/FX-V1 và U-A100 để tính rồi hiển thị/xuất | Đủ đúng L2–L5, bốn số dòng như phiếu, tổng 69.800.000 VND; A không đổi; không có lần quy đổi thứ hai |
| Thay ngày có kiểm soát | Giữ DOC-V1/FX-V1, chuyển B sang C | Tập khóa không đổi, B 68.900.000 → C 69.800.000; cầu nối +900.000 giải thích bởi L2/L3 |
| Nhánh thiếu rate | Thêm riêng X1 100 GBP khi dùng C | Có 5 dòng trong phạm vi, 1 dòng lỗi; 69.800.000 chỉ là tổng phần tính được và NOT_CERTIFIED; không ký tổng đầy đủ |
| Khôi phục sau lỗi | Loại X1 khỏi ca độc lập, trở về dữ kiện chuẩn DOC-V1/FX-V1 | Chạy lại kiểm tập khóa, số dòng và trạng thái; chỉ chứng nhận fixture chuẩn khi không còn dòng lỗi, không tự nhận X1 đã được quy đổi |

Hồ sơ thực tế cần bổ sung định danh truy vấn/mô hình, cấu hình đã đọc lại và bằng chứng hiển thị/xuất dữ liệu theo quyền. Tính tay các số đúng chỉ đạt cổng kiểm fixture; các cổng triển khai và runtime vẫn để chưa xác minh cho đến khi có quan sát thật. Chi tiết ca thiếu rate và FX-V2 nằm ở mục 7; các ca phải bắt đầu lại từ dữ kiện riêng, không gộp thay đổi của chúng.

## 6. Đưa hợp đồng vào chuỗi SAP mà không quy đổi hai lần

### 6.1. Chỉ định tầng chịu trách nhiệm quy đổi

Một chuỗi phân tích có thể đi từ nguồn S/4HANA qua CDS, SAP Datasphere hoặc BW/4HANA đến SAP Analytics Cloud. Không phải mọi hệ thống đều có đủ tất cả các tầng này.

Với mỗi chỉ tiêu, ghi rõ tầng nào tạo ra số tiền đích:

```mermaid
flowchart TD
    A["Chốt mục đích và số tiền nguồn"] --> B{"Dùng số đã ghi nhận?"}
    B -->|Có| C["Đọc đúng cột tiền và loại tiền ở nguồn"]
    B -->|Không| D["Chọn loại, ngày, tiền đích và bộ tỷ giá"]
    D --> E["Quy đổi tại một tầng đã chỉ định"]
    C --> F["Giữ tập dòng và phạm vi quyền"]
    E --> F
    F --> G["Đối chiếu dòng, tổng và trạng thái lỗi"]
    G --> H["Hiển thị chính sách cùng kết quả"]
```

Ví dụ, nếu Datasphere đã tạo `AmountInVND_M_PostingDate`, story SAC phải sử dụng nó như một measure VND đúng ngữ nghĩa. Không tiếp tục coi nó là USD rồi áp thêm quy đổi. Ngược lại, nếu SAC được giao quy đổi từ measure nguyên tệ, nguồn phải giữ tiền nguồn và mức chi tiết cần thiết.

### 6.2. Điểm kiểm tra ở ABAP CDS

ABAP CDS cung cấp hàm `currency_conversion` với đầu vào số tiền, tiền nguồn, tiền đích và ngày tỷ giá, cùng các lựa chọn khác. Khi triển khai, đối chiếu cú pháp và kiểu dữ liệu của đúng phiên bản; không sao chép máy móc giữa DDIC-based view và view entity. [SAP Help: Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions)

Một mảnh biểu thức minh họa việc làm rõ hợp đồng, không phải định nghĩa view hoàn chỉnh:

```abap
currency_conversion(
  amount             => SignedTransactionAmount,
  source_currency    => TransactionCurrency,
  target_currency    => $parameters.P_TargetCurrency,
  exchange_rate_date => PostingDate,
  exchange_rate_type => $parameters.P_RateType,
  error_handling     => 'SET_TO_NULL'
) as AmountAtReportingPolicy
```

Ở đây tên trường và tham số là tên thiết kế của bài học. Cần khai báo chúng bằng kiểu phù hợp trong đối tượng thực tế, gắn ngữ nghĩa tiền tệ cho measure và kiểm tra thang số tiền. Đoạn này không xác nhận đã biên dịch hoặc đã chạy trên một hệ thống SAP.

Chọn `SET_TO_NULL` không có nghĩa là chất lượng dữ liệu đã được giải quyết. Cần phát hiện, đếm và báo các dòng không quy đổi được. Nếu phía trên dùng tổng bỏ qua null, báo cáo vẫn có thể cho một con số nhưng thiếu tiền. Nếu yêu cầu bắt buộc mọi dòng phải quy đổi được, thiết kế cần chặn tổng chính thức hoặc dùng cơ chế thất bại phù hợp.

Tài liệu hàm cũng mô tả lựa chọn giữ nguyên số nguồn khi lỗi. Đây là hành vi nguy hiểm nếu phía trên tiếp tục gắn nhãn tiền đích cho giá trị đó. Không dùng cách giữ nguyên số nguồn như một fallback âm thầm cho KPI tiền đích.

### 6.3. Điểm kiểm tra ở SAP Datasphere

Nếu quy đổi trong Datasphere, cần chuẩn bị các đối tượng tỷ giá/currency conversion được sản phẩm hỗ trợ, xác định tiền nguồn, tiền đích, reference date và exchange rate type tương ứng. Dữ liệu TCUR* được dùng trong cơ chế này phải thuộc đúng nguồn/client theo thiết kế triển khai. Việc đã nạp dữ liệu chứng từ không chứng minh đã có bộ tỷ giá tương ứng. [SAP Help: Use Currency Conversion](https://help.sap.com/docs/PRODUCT_ID/c8a54ee704e94e15926551293243fd1d/1ba4554f0aaf40f7b5c0e430eb2da510.html?locale=en-US&state=PRODUCTION&version=cloud)

Các bằng chứng cần giữ khi thử C:

- Measure đầu vào vẫn là số nguyên tệ của L2–L5.
- Reference date lấy từ ngày ghi sổ, không phải ngày nạp.
- Exchange rate type là M theo nghĩa đã phê duyệt.
- Tiền đích VND và bộ tỷ giá FX-V1 được xác định ở đúng tầng thử nghiệm.
- L2 chọn bản ghi có hiệu lực 01/01 với 25.500, không phải bản 03/01.
- Tổng 69.800.000 đi kèm bốn dòng hợp lệ, không có dòng thiếu tỷ giá bị rơi âm thầm.

Trong môi trường có nhiều hệ thống nguồn, cần tránh trộn các bộ tỷ giá khác nhau vào cùng định danh mà không thể truy vết. Cùng mã M không đảm bảo cùng số rate giữa hai hệ thống.

### 6.4. Điểm kiểm tra ở SAC

Trước hết xác định mô hình đang dùng số đã quy đổi từ nguồn, mô hình acquired dùng bảng quy đổi của SAC, hay một kết nối live có khả năng quy đổi cụ thể. Các trường hợp này không dùng chung một quy trình cấu hình.

Với bảng quy đổi của SAC, tài liệu mô tả các chiều chọn tỷ giá như tiền nguồn, tiền đích, hiệu lực và các thiết lập phù hợp về rate type, category/rate version. Vì vậy, kiểm thử E phải chứng minh đúng bộ kế hoạch được chọn, không chỉ đúng tiền VND. Không mặc định một giá trị trống khớp mọi rate type, hoặc một tỷ giá generic luôn thay được rate version riêng. [SAP Help: Learn About Currency Conversion Tables](https://help.sap.com/docs/PRODUCT_ID/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html)

Nếu dùng tính năng quy đổi trên story live SAP Datasphere model được hỗ trợ, cần kiểm tra các thiết lập ngày cố định/ngày hiện tại và exchange rate type của chính trường hợp đó; không suy ra mọi story live đều có khả năng giống nhau. [SAP Help: Perform Currency Conversion for a Datasphere Model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/4a586e4c721542769cc209f31e374e50.html)

### 6.5. BW/4HANA và các tầng trung gian

Nếu doanh nghiệp đã chuẩn hóa quy đổi tại BW/4HANA, mô hình phía sau cần sử dụng đúng key figure và chính sách đã được cấu hình ở đó. Hồ sơ bàn giao phải chỉ ra nguồn tiền, tiền đích, loại/ngày tỷ giá và đặc điểm của quy đổi trong truy vấn hoặc luồng xử lý đang dùng.

Không tạo thêm một phép tính giản lược ở story để “làm giống” mà chưa chứng minh tương đương về dữ liệu, thời điểm, chiều tỷ giá và làm tròn. Bài này không quy định một transaction code hoặc conversion type BW dùng được cho mọi hệ thống.

## 7. Xử lý ngoại lệ: con số có thể tồn tại nhưng tổng chưa được chứng nhận

### 7.1. Thiếu tỷ giá cho một dòng

Bổ sung ca thử độc lập `X1 = 100 GBP`, ngày ghi sổ 02/01/2027, không có GBP → VND trong FX-V1. X1 không nằm trong tổng chuẩn L2–L5; chỉ được thêm khi chạy ca thiếu tỷ giá.

Đầu ra mong đợi của ca này:

```text
Số dòng trong phạm vi:             5
Dòng quy đổi được hoặc IDENTITY:   4
Dòng thiếu tỷ giá:                 1
Tổng phần đã tính được theo C:     69.800.000 VND
Trạng thái tổng đầy đủ:            NOT_CERTIFIED
Dòng cần xử lý:                    X1, GBP → VND, M, 2027-01-02
```

Không cộng 100 GBP như 100 VND. Không tự coi thiếu rate là rate bằng 1 hoặc số tiền bằng 0. Nếu giao diện được phép hiển thị tổng phần đã tính, nhãn và trạng thái phải nói rõ chưa đầy đủ; không dùng cùng cách hiển thị với tổng đã chứng nhận.

### 7.2. Có tỷ giá nhưng chỉ có hiệu lực sau ngày yêu cầu

Đổi ngày yêu cầu EUR → VND thành 30/11/2026. Bảng FX-V1 chỉ bắt đầu từ 01/12. Theo quy tắc mẫu, không có tỷ giá hợp lệ.

Không lấy bản đầu tiên trong bảng vì “gần nhất”. Gần nhất theo trị tuyệt đối có thể là tỷ giá tương lai. Nếu doanh nghiệp muốn cơ chế fallback khác, phải được phê duyệt, có nhãn và kiểm thử riêng; không thêm trong lúc chữa một báo cáo lỗi.

### 7.3. Tỷ giá bị sửa hồi tố

Ca độc lập: FX-V2 thay USD M có hiệu lực 01/01 từ 25.500 lên 25.550; các bản khác giữ nguyên. Dùng lại C trên cùng DOC-V1:

```text
USD ròng = 2.000 - 200 = 1.800 USD
Tác động = 1.800 × (25.550 - 25.500) = 90.000 VND
Tổng C tại FX-V2 = 69.890.000 VND
```

Không thay FX-V1 trong các ca chuẩn rồi cộng thêm 90.000 lần nữa. Đây là một phiên bản tỷ giá khác, không phải giao dịch bổ sung. Để tái hiện tổng 69.800.000 ban đầu, cần khả năng sử dụng lại bộ tỷ giá cũ hoặc bằng chứng tính toán đủ chi tiết, tùy thiết kế đã chọn.

### 7.4. Số tiền âm và tỷ giá

Dòng điều chỉnh âm vẫn cần giữ dấu theo định nghĩa chỉ tiêu. Không lấy trị tuyệt đối của L3 trước quy đổi rồi trừ lại bằng một logic giao diện không được kiểm soát.

Cũng không suy “tỷ giá âm” là điều chỉnh giảm. Dấu số tiền và cách biểu diễn yết giá kỹ thuật là hai khái niệm khác nhau; dùng cơ chế sản phẩm hỗ trợ và kiểm tra ngữ nghĩa nguồn.

### 7.5. Thiếu quyền hoặc dữ liệu chưa đồng bộ

Nếu người dùng không được đọc một số chứng từ, tổng của họ phải được tính đúng phạm vi quyền được công bố. Không mở quyền chỉ để làm tổng khớp với người quản trị.

Nếu chứng từ là DOC-V2 nhưng tỷ giá vẫn FX-V1, có thể đó là tổ hợp hợp lệ hoặc chưa đủ mới theo SLA. Điều quan trọng là công bố rõ hai mốc, không chỉ đặt một dòng “last refreshed” mơ hồ cho cả chuỗi.

## 8. Quy trình thực hành triển khai và kiểm chứng

### Bước 1: viết hai câu mô tả trước khi cấu hình

- Câu định nghĩa: “Chỉ tiêu C là doanh số nguyên tệ của các dòng ghi sổ tháng 01/2027, quy đổi sang VND theo M tại ngày ghi sổ từng dòng.”
- Câu giới hạn: “C là số tính lại phục vụ báo cáo, không cam kết bằng cột VND đã ghi nhận của nguồn.”

Nếu hai câu này bị phản đối, xử lý định nghĩa trước, không sửa thuật toán để đạt một tổng đã được đưa ra mà không rõ cơ sở.

### Bước 2: khóa tập dòng chuẩn

Ghi tập khóa `{L2, L3, L4, L5}`, bộ chứng từ DOC-V1, người dùng và phạm vi công ty. Kiểm tra không có nhân dòng do join bảng tỷ giá hoặc bảng thuộc tính.

Không chỉ so số lượng bốn: một dòng bị mất và một dòng bị lặp vẫn có thể giữ số lượng nhưng sai tập khóa. Cần đối chiếu khóa và số tiền có dấu theo dòng.

### Bước 3: xác nhận ánh xạ của từng quyết định

| Quyết định nghiệp vụ | Dữ kiện cấu hình/mô hình cần đọc lại |
| --- | --- |
| M theo ngày ghi sổ | Trường ngày truyền thực sự là `PostingDate`; không lấy ngày hệ thống |
| VND | Tiền đích của phép đổi và ngữ nghĩa measure đều là VND |
| Tập tháng 01 | Bộ lọc kỳ áp dụng theo ngày ghi sổ, độc lập với rate date |
| FX-V1 | Nguồn/bản tỷ giá có thể xác định và không đổi giữa các ca |
| Thiếu tỷ giá không được coi đủ | Trạng thái và số đếm lỗi đi tới nơi hiển thị tổng |
| Giữ số đã ghi riêng | Cột A không bị ghi đè bằng kết quả của C |

### Bước 4: kiểm tra dòng đại diện trước khi kiểm tra tổng

Chọn L2 để phát hiện khác ngày, L3 để phát hiện sai dấu, L4 để kiểm tra tiền nguồn thứ hai và L5 để kiểm tra giữ nguyên VND. Bốn dòng này có mục đích khác nhau; không thay chúng bằng bốn dòng giống hệt nhau chỉ để đủ số lượng.

### Bước 5: đối chiếu kết quả và giải thích chênh lệch

So sánh B/C/D/E dưới cùng một tập dòng. Ghi rõ phép trừ “kết quả mới − kết quả tham chiếu” trong mọi bảng chênh lệch. Cùng một trị tuyệt đối 180.000 nhưng đảo chiều trừ sẽ làm sai lời giải thích tăng/giảm.

### Bước 6: kiểm tra hồi quy khi có thay đổi

Khi đổi loại hoặc ngày tỷ giá, cần kiểm tra cả bảng chi tiết, tổng, KPI, xuất dữ liệu và bộ lọc được lưu. Một story còn dùng default cũ có thể làm cùng tên chỉ tiêu trả hai chính sách.

Không tuyên bố đã kiểm thử runtime nếu mới tính tay bộ mẫu. Hồ sơ có thể phân biệt: tính toán fixture đã kiểm, mô hình đã triển khai, truy vấn đã chạy và giao diện đã xác minh.

## 9. Ma trận kiểm thử có số kỳ vọng

Các ca độc lập cùng dùng DOC-V1 và FX-V1, trừ khi ô dữ kiện ghi rõ thay đổi. Không cộng kết quả các ca với nhau.

| Mã | Thiết lập/thao tác | Kết quả kỳ vọng | Lỗi được phát hiện |
| --- | --- | --- | --- |
| T01 | Chính sách A, chọn tháng 01 theo ngày ghi sổ | L2–L5, 69.980.000 VND | Vô tình quy đổi lại số đã ghi |
| T02 | Chính sách B | 68.900.000 VND | Nhầm ngày chứng từ thành ngày ghi sổ |
| T03 | Chính sách C | 69.800.000 VND | Sai ngày hoặc chọn tỷ giá tương lai |
| T04 | Chính sách D, ngày cố định 03/01 | 70.260.000 VND | Một tầng vẫn dùng ngày từng dòng hoặc ngày hiện tại |
| T05 | Chính sách E | 66.200.000 VND | Đổi dữ liệu actual sang plan hoặc chọn nhầm bộ tỷ giá |
| T06 | Chỉ L2, chính sách C | 51.000.000 VND, rate 25.500, hiệu lực 01/01 | Lấy rate 03/01 vì mới nhất |
| T07 | Chỉ L3, chính sách C | -5.100.000 VND | Mất dấu điều chỉnh |
| T08 | Chỉ L5, chính sách C | 10.000.000 VND, IDENTITY | Quy đổi hai lần hoặc yêu cầu rate VND → VND không cần thiết |
| T09 | Chuyển B sang C nhưng giữ bộ lọc kỳ | Tập khóa vẫn L2–L5; tăng 900.000 VND | Đổi nhầm ngày lọc kỳ |
| T10 | So C với A | Chênh C − A = -180.000 VND, giải thích -200.000 và +20.000 | Ép bằng nguồn hoặc viện lý do làm tròn |
| T11 | Thêm X1 100 GBP vào ca C | 1 dòng thiếu rate; tổng phần đã tính 69.800.000 nhưng NOT_CERTIFIED | Null bị bỏ qua mà không cảnh báo |
| T12 | EUR → VND, M, yêu cầu 30/11/2026 | MISSING_RATE | Lấy tỷ giá tương lai |
| T13 | Chỉ thay FX-V2 như mục 7.3, dùng C | 69.890.000 VND; tăng 90.000 so FX-V1 | Không truy vết sửa hồi tố |
| T14 | Mở lại D vào ngày khác nhưng vẫn DOC-V1/FX-V1 | Giữ 70.260.000 và ngày cố định 03/01 | Ngày cố định bị thay bằng ngày hiện tại |
| T15 | Join bảng tỷ giá làm L2 khớp ba dòng hiệu lực | Kiểm tra cardinality phải phát hiện; không chấp nhận tổng mới | Join chỉ theo cặp tiền mà thiếu điều kiện hiệu lực/chọn một bản |

Ca T15 không yêu cầu một con số “đúng” cho dữ liệu đã bị nhân bản. Nó yêu cầu phép kiểm tra thất bại và ngăn chứng nhận tổng.

## Lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa có thể kiểm chứng |
| --- | --- | --- |
| Dùng M vì đó là default, không có định nghĩa chỉ tiêu | Cấu hình chạy được nhưng sai mục đích | Chốt hợp đồng và so với ít nhất một loại tỷ giá khác |
| Hiểu average rate là hệ thống tự lấy trung bình số học của mọi rate trong tháng | Không giải thích được rate thực tế | Đọc cấu hình/bảng tỷ giá được dùng; kiểm tra dòng rate và hiệu lực |
| Dùng ngày hôm nay cho báo cáo lịch sử mà không công bố | Refresh làm đổi số cũ | Dùng đúng ngày đã duyệt hoặc ghi nhãn rõ chính sách động |
| Đổi ngày lọc kỳ khi chỉ muốn đổi ngày quy đổi | Thêm/bớt giao dịch, chênh lệch bị trộn nguyên nhân | Tách hai tham số/ánh xạ ngày và kiểm tập khóa |
| Chọn dòng tỷ giá mới nhất không xét ngày | Lấy tỷ giá tương lai | Kiểm thử 02/01 với bản mới từ 03/01 |
| Tính lại số đã ghi nguồn rồi vẫn gọi là số đã ghi | Đối chiếu nguồn không khớp | Giữ riêng cột A và cột tính lại; lập cầu nối theo dòng |
| Giữ số nguồn khi thiếu rate và gắn nhãn VND | Tổng lẫn các tiền khác nhau | Đánh dấu lỗi và chặn tổng đầy đủ theo chính sách |
| Đếm tổng dòng hợp lệ nhưng không đếm dòng lỗi | Tổng thiếu mà vẫn có vẻ hợp lý | Kiểm cả số dòng trong phạm vi, dòng đổi được và dòng lỗi |
| Coi cùng ngày quy đổi là đủ tái lập | Tỷ giá sửa hồi tố làm đổi kết quả | Lưu dấu bộ tỷ giá, thời điểm đọc và chính sách phiên bản |
| Quy đổi tại Datasphere rồi lại quy đổi ở story | Giá trị sai hàng nghìn hoặc hàng triệu lần | Chỉ định một tầng quy đổi và kiểm tra lineage measure |
| Join mỗi giao dịch với mọi bản tỷ giá của cặp tiền | Nhân dòng và nhân tiền | Dùng cơ chế hỗ trợ hoặc bảo đảm chọn đúng một bản, kiểm cardinality |
| Dùng phép nhân giản lược cho giá trị kỹ thuật chưa chuẩn hóa | Sai hệ số/thang số hoặc chiều tỷ giá | Kiểm cách biểu diễn và đối chiếu dòng chuẩn bằng chức năng sản phẩm |

## Bài thực hành

Chỉ sử dụng dữ kiện trong bài. Mỗi bài là một ca độc lập, không tự thêm chứng từ hoặc rate ngoài bảng.

### Bài 1: chọn đúng cơ sở chỉ tiêu

Một yêu cầu viết: “Cần số doanh số tháng 01 đúng như VND đã ghi nhận tại nguồn để đối chiếu.” Người phát triển đề xuất chính sách C vì M là loại quen thuộc.

1. Chọn A hay C và giải thích.
2. Ghi tổng kỳ vọng.
3. Nếu vẫn cần C để phân tích, đặt tên cột thế nào để không gây nhầm?
4. Viết một tiêu chí chấp nhận ngăn báo cáo ghi đè số đã ghi nguồn.

### Bài 2: kiểm tra hai vai trò ngày

Giữ tập L2–L5 và đổi từ B sang C.

1. Tính số tiền đổi thêm của L2 và L3.
2. Tính chênh tổng.
3. Giải thích vì sao L1 không được đưa vào hoặc lấy ra do thao tác đổi ngày tỷ giá này.
4. Ghi hai trường ngày cần đọc lại trong mô hình.

### Bài 3: phát hiện tỷ giá tương lai

Một bản chạy chính sách C trả kết quả bằng chính sách D: 70.260.000 VND. Log cho thấy người dùng không đổi tham số.

1. Nêu một lỗi tra cứu có thể gây ra kết quả này dựa trên FX-V1.
2. Chọn dòng kiểm thử tốt nhất để thấy chênh lệch.
3. Ghi ngày yêu cầu, ngày hiệu lực phải dùng và rate đúng của dòng đó.
4. Nêu bằng chứng bổ sung cần có trước khi kết luận đây là nguyên nhân thực tế.

### Bài 4: bộ tỷ giá kế hoạch

Người quản lý muốn nhìn doanh số thực tế theo ZPLN để so sánh tại tỷ giá kế hoạch.

1. Tính tổng kỳ vọng theo E.
2. Tính chênh E − C.
3. Có cần đổi L2–L5 thành dữ liệu kế hoạch không?
4. Nếu mô hình SAC sử dụng rate version riêng, nêu thông tin cần kiểm tra thay vì mặc định mã ZPLN tự được dùng.

### Bài 5: dữ liệu thiếu và sửa hồi tố

Lần chạy thứ nhất thêm X1 theo mục 7.1 vào C. Lần chạy thứ hai không có X1 nhưng dùng FX-V2 ở mục 7.3.

1. Với lần thứ nhất, ghi tổng phần tính được, số dòng thiếu và trạng thái tổng.
2. Với lần thứ hai, tính tổng mới và cầu nối từ FX-V1.
3. Giải thích vì sao không được cộng 100, 90.000 và tổng C vào cùng một con số.
4. Viết một câu hiển thị đủ rõ để người dùng không nhầm tổng một phần với tổng đủ.

## Câu hỏi tự kiểm tra

1. Mã loại tỷ giá có đủ để chứng minh hai hệ thống sẽ cho cùng kết quả không?
2. Ngày quy đổi và ngày bắt đầu hiệu lực của rate khác nhau như thế nào?
3. Cùng ngày quy đổi nhưng bảng tỷ giá sửa hồi tố có thể làm kết quả khác không?
4. Vì sao `SET_TO_NULL` mà không kiểm số dòng lỗi có thể gây sai tổng?
5. Một chênh lệch giữa số tính lại và số đã ghi nguồn có luôn là lỗi không?
6. Khi nào có thể gộp dòng trước quy đổi và cần kiểm soát thêm điều gì?

## Gợi ý đáp án và cách tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Chọn A vì mục đích là tái hiện số đã ghi nhận của nguồn, không tính lại một chính sách báo cáo khác. Tổng là **69.980.000 VND**. Có thể giữ riêng cột “Doanh số tính lại: M theo ngày ghi sổ, VND” cho C và “Doanh số VND đã ghi nhận” cho A. Tiêu chí mẫu: với DOC-V1 và tập L2–L5, khi chạy quy đổi C thì cột A và dữ liệu nguồn giữ nguyên 69.980.000; C là 69.800.000 và cầu nối C − A là −180.000, không bị ghi đè vào cột A.

**Bài 2.** L2 tăng **1.000.000**, L3 giảm **100.000**, tổng tăng **900.000 VND**. L1 vẫn ngoài phạm vi vì ngày ghi sổ của nó là 30/12 và bộ lọc tháng 01 chưa đổi. Đọc lại trường dùng lọc kỳ (`PostingDate`) và trường truyền vào ngày quy đổi (từ `DocumentDate` chuyển thành `PostingDate`), không chỉ đọc tên bộ lọc trên giao diện.

**Bài 3.** Một giả thuyết là thuật toán lấy bản tỷ giá mới nhất trong toàn FX-V1, nên dùng mức từ 03/01 cho các dòng ngày 02/01. Chọn L2: yêu cầu 02/01, bản hợp lệ phải có hiệu lực 01/01, rate **25.500**, kết quả **51.000.000** thay vì 51.400.000. Kết quả trùng D chỉ là dấu hiệu, chưa đủ chứng minh: còn phải đọc ngày thực truyền, rate/bản hiệu lực được chọn, bộ tỷ giá và kiểm không có tầng khác đổi ngày hoặc quy đổi lại.

**Bài 4.** E bằng **66.200.000 VND**, E − C bằng **−3.600.000 VND**. Không đổi dữ liệu actual; chỉ đổi chính sách tỷ giá cho đúng câu hỏi. Với SAC, kiểm đúng bảng quy đổi, model/measure, target currency, date, category/rate version và rate type có hiệu lực, cùng kết quả dòng đại diện. Không giả định một mã ở nguồn sẽ tự thành rate version của SAC.

**Bài 5.** Lần thứ nhất có 5 dòng trong phạm vi, 4 dòng tính được hoặc IDENTITY, **1 dòng thiếu**, tổng phần đã tính **69.800.000 VND**, **NOT_CERTIFIED**. Lần thứ hai có bốn dòng chuẩn; tổng mới **69.890.000 VND**, tăng **90.000** do 1.800 USD ròng nhân phần tăng 50 VND/USD. Không cộng 100 GBP vào VND và không gộp hai ca độc lập. Nhãn mẫu: “69.800.000 VND là phần đã quy đổi; còn 1 dòng GBP thiếu tỷ giá M tại 02/01/2027. Chưa xác nhận tổng đầy đủ.”

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Cần cùng ý nghĩa/cấu hình, cặp tiền, ngày, bộ dữ liệu tỷ giá, quy tắc kỹ thuật và dữ liệu nguồn. Cùng mã M có thể trỏ tới các số rate khác nhau ở hai hệ thống.
2. Ngày quy đổi là ngày mà phép tính yêu cầu. ValidFrom là ngày bắt đầu áp dụng của bản ghi tỷ giá được chọn. Trong FX-V1, yêu cầu 02/01 dùng bản từ 01/01 nếu chưa có bản mới trước hoặc đúng 02/01.
3. Có. FX-V2 trong bài làm C tăng 90.000 dù DOC-V1 và ngày quy đổi không đổi. Phải theo dõi phiên bản hoặc bằng chứng bộ tỷ giá đã dùng.
4. Vì phép tổng phía trên có thể bỏ qua null và vẫn trả một số thiếu dữ liệu. Cần trạng thái quy đổi, số dòng lỗi và chính sách chặn/cảnh báo tổng đầy đủ.
5. Không. Có thể do hai chính sách khác mục đích, như A và C. Chỉ kết luận lỗi khi sai hợp đồng hoặc không giải thích được bằng bằng chứng; không ép bằng nhau một cách máy móc.
6. Chỉ xem xét gom nhóm khi mọi điều kiện ảnh hưởng phép đổi đều đồng nhất và không mất dữ kiện chọn rate. Vẫn phải chứng minh tương đương với chính sách làm tròn/độ hạt đã chốt; gộp qua nhiều ngày hoặc loại tỷ giá thường không đáp ứng điều kiện này.

</details>

## Checklist nghiệm thu chỉ tiêu

- [ ] Có tên và mục đích phân biệt số đã ghi nguồn với số tính lại.
- [ ] Số tiền nguồn được gắn đúng mã tiền và giữ đúng dấu.
- [ ] Loại tỷ giá có ý nghĩa được xác nhận tại hệ thống thực tế.
- [ ] Vai trò ngày quy đổi được mô tả bằng trường hoặc tham số cụ thể.
- [ ] Ngày lọc kỳ và ngày tỷ giá không bị gộp ngầm.
- [ ] Tiền đích và đơn vị measure nhất quán ở truy vấn, mô hình và giao diện.
- [ ] Nguồn/bộ tỷ giá và chính sách sửa hồi tố được xác định.
- [ ] Có ca sát ngày hiệu lực để phát hiện dùng tỷ giá tương lai.
- [ ] Có ca tiền nguồn thứ hai, số âm và tiền nguồn bằng tiền đích.
- [ ] Thiếu rate không bị biến thành 0, 1 hoặc số nguyên tệ gắn nhãn tiền đích.
- [ ] Tổng không được chứng nhận đầy đủ khi còn dòng không quy đổi được.
- [ ] Chỉ một tầng được giao tạo measure quy đổi, không đổi lần hai ngoài ý muốn.
- [ ] Kiểm tập khóa, cardinality và số tiền từng dòng, không chỉ so một tổng.
- [ ] Kết quả mẫu và chênh lệch được tính lại với chiều trừ rõ ràng.
- [ ] Phân biệt được điều đã kiểm trên fixture với điều đã chạy thực tế trong SAP.

## Tài liệu tham khảo

Các nguồn sau dùng để xác minh khả năng và ngữ nghĩa sản phẩm ở đúng phạm vi tài liệu. Bảng chứng từ, tỷ giá FX-V1/FX-V2, chính sách A–E, kiểm thử và bài tập là thiết kế độc lập của bài học. Khi triển khai phải chọn đúng edition, release và loại mô hình của hệ thống đang dùng.

1. [SAP S/4HANA Cloud: Exchange Rates](https://help.sap.com/docs/SAP_S4HANA_CLOUD/a376cd9ea00d476b96f18dea1247e6a5/8c01d153c9684608e10000000a174cb4.html) — Loại tỷ giá và ý nghĩa Valid From trong bối cảnh ứng dụng tỷ giá.
2. [ABAP CDS View Entity: Unit and Currency Conversion Functions](https://help.sap.com/docs/abap-cloud/abap-keywords-standard-abap/cds-ddl-cds-view-entity-unit-and-currency-conversion-functions) — Đầu vào ngày/loại tỷ giá, kiểu dữ liệu và các cách xử lý lỗi của hàm quy đổi; đối chiếu bản tài liệu phù hợp trước khi dùng mã.
3. [SAP Datasphere: Use Currency Conversion](https://help.sap.com/docs/PRODUCT_ID/c8a54ee704e94e15926551293243fd1d/1ba4554f0aaf40f7b5c0e430eb2da510.html?locale=en-US&state=PRODUCTION&version=cloud) — Chuẩn bị đối tượng quy đổi và thiết lập reference date của trường hợp sử dụng tương ứng.
4. [SAP Datasphere: Set Up Currency Conversion](https://help.sap.com/docs/SAP_DATASPHERE/6eb1eff34e4c4b1f90adfbfba1334240/a899d7be6bfc1014a79e69594ccc91ad.html) — Bối cảnh chuẩn bị dữ liệu tỷ giá, nguồn và client trong nội dung nghiệp vụ được mô tả.
5. [SAP Analytics Cloud: Learn About Currency Conversion Tables](https://help.sap.com/docs/PRODUCT_ID/00f68c2e08b941f081002fd3691d86a7/9348d55977e94994ab27bf031389d8f2.html) — Các thuộc tính chọn rate trong bảng quy đổi SAC và phạm vi của category/rate version.
6. [SAP Analytics Cloud: Perform Currency Conversion for a Datasphere Model](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/18850a0e13944f53aa8a8b7c094ea29e/4a586e4c721542769cc209f31e374e50.html) — Tính năng quy đổi trong story cho loại live Datasphere model được tài liệu hỗ trợ; lưu ý phạm vi phiên bản và điều kiện áp dụng.
