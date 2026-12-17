# Đánh giá AI hỗ trợ trích xuất hoặc đề xuất xử lý chứng từ bằng bộ mẫu đã gán kết quả đúng và ngưỡng chuyển người kiểm tra

## 1. Vì sao phải đánh giá AI bằng bộ mẫu có kết quả đúng?

Trong triển khai ERP, doanh nghiệp tiếp nhận nhiều loại chứng từ như hóa đơn nhà cung cấp, đơn mua hàng, phiếu giao nhận, vận đơn, biên bản nghiệm thu, đề nghị thanh toán, sao kê ngân hàng và hồ sơ khách hàng. Nhân viên thường phải đọc tài liệu, nhập dữ liệu, phân loại, đối chiếu với chứng từ liên quan rồi chuyển đến đúng người phê duyệt. Khối lượng lớn, định dạng không đồng nhất và lỗi nhập liệu có thể làm chậm quy trình mua hàng, bán hàng, kho và kế toán.

AI có thể hỗ trợ **trích xuất thông tin** từ chứng từ hoặc **đề xuất bước xử lý** như phân loại loại chứng từ, gợi ý nhà cung cấp, ghép hóa đơn với PO/phiếu nhận, đề xuất tài khoản hoặc cost center, phát hiện khả năng trùng và định tuyến đến nhóm xử lý. Tuy nhiên, một kết quả trông hợp lý không có nghĩa là đúng. Mô hình có thể đọc nhầm số tiền, nhầm mã số thuế, bỏ dấu âm, nhầm ngày, suy đoán trường bị thiếu hoặc đề xuất nhầm đối tượng.

Vì vậy, trước khi đưa AI vào quy trình ERP, dự án cần một **bộ mẫu đã gán kết quả đúng (labeled/ground-truth dataset)** để đo chất lượng và một **ngưỡng chuyển người kiểm tra (human-review threshold)** được xác định theo loại trường, loại chứng từ và hậu quả của sai sót. Mục tiêu là biết AI làm tốt ở đâu, chưa đáng tin ở đâu, trường hợp nào phải dừng tự động và ai có quyền xác nhận trước khi ghi sổ hoặc thực hiện hành động có tác động tài chính.

Trong dịch vụ **ERP_IMPLEMENTATION**, việc đánh giá này gắn với khảo sát quy trình, fit-gap, tích hợp, phân quyền, cấu hình workflow, di chuyển dữ liệu, kiểm thử liên phòng ban, nghiệm thu và hỗ trợ vận hành. AI chỉ là một thành phần trong quy trình kiểm soát; chất lượng cuối cùng phải được đo bằng kết quả nghiệp vụ và khả năng truy vết, không chỉ bằng điểm confidence của mô hình.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt AI trích xuất trường dữ liệu với AI phân loại, đối chiếu hoặc đề xuất hành động.
- Thiết kế bộ mẫu có nhãn đúng, hướng dẫn gán nhãn và quy trình xử lý bất đồng.
- Chia dữ liệu train, validation, calibration và test để tránh rò rỉ dữ liệu.
- Chọn metric theo trường dữ liệu và quyết định nghiệp vụ; đánh giá precision, coverage, review rate và lỗi nghiêm trọng.
- Xây ngưỡng confidence kết hợp quy tắc kiểm tra và điều kiện bắt buộc chuyển người.
- Thiết kế luồng human-in-the-loop, audit trail, bảo vệ dữ liệu và theo dõi chất lượng sau go-live.

## 2. Phân biệt hai nhóm AI hỗ trợ chứng từ

### 2.1. AI trích xuất thông tin

AI đọc tài liệu đầu vào và trả về giá trị của các trường dữ liệu, có thể kèm vị trí trên trang và độ tin cậy:

| Loại chứng từ | Trường có thể trích xuất | Kiểm tra nghiệp vụ liên quan |
|---|---|---|
| Hóa đơn nhà cung cấp | Số hóa đơn, ngày, mã số thuế, tên NCC, tiền tệ, trước thuế, thuế, tổng thanh toán | NCC có tồn tại? Hóa đơn trùng? Tổng tiền có khớp các thành phần? |
| Đơn mua hàng | Số PO, NCC, mã hàng, số lượng, đơn giá, ngày giao | PO có được duyệt? Còn hiệu lực? Còn lượng được phép nhận? |
| Phiếu giao nhận/biên bản nhận hàng | Số tham chiếu, kho, mã hàng, số lượng, lô/serial, ngày nhận | Có khớp PO, lịch giao và xác nhận của kho? |
| Sao kê ngân hàng | Ngày giao dịch, số tiền, tài khoản đối ứng, nội dung, mã tham chiếu | Giao dịch có thuộc tài khoản công ty? Có bị nhập trùng? |
| Đề nghị thanh toán | Người đề nghị, nhà cung cấp, số tiền, hạn thanh toán, tài liệu đính kèm | Người đề nghị có quyền? Có hóa đơn và phê duyệt hợp lệ? |
| Chứng từ vận tải | Số vận đơn, đơn vị vận chuyển, ngày giao/nhận, POD, phí | Có liên kết đúng shipment, đơn hàng và khách hàng? |

Đầu ra trích xuất thường là **giá trị dự kiến**, không phải bằng chứng rằng nghiệp vụ đã xảy ra. Ví dụ, ngày ghi trên vận đơn không tự chứng minh khách đã nhận hàng; số tiền trên hóa đơn không tự chứng minh hóa đơn hợp lệ hoặc đã được phê duyệt.

### 2.2. AI phân loại hoặc đề xuất xử lý

AI có thể đưa ra một nhãn hoặc gợi ý:

- Loại chứng từ: hóa đơn mua, credit note, biên bản giao nhận, sao kê.
- Nhà cung cấp/khách hàng có khả năng tương ứng với master data.
- Hóa đơn có thể khớp PO và GR nào.
- Chi phí có thể thuộc tài khoản, cost center hoặc project nào.
- Hồ sơ nên đi đến workflow mua hàng, kế toán AP, kho hay kiểm soát.
- Chứng từ có dấu hiệu trùng, thiếu thông tin hoặc bất thường cần xem xét.

Đề xuất này phải được đánh giá theo **đúng quyết định đích**. Chọn đúng loại chứng từ không đồng nghĩa chọn đúng nhà cung cấp; gợi ý đúng PO không đồng nghĩa số lượng nhận và giá trị hóa đơn đã khớp; gợi ý đúng tài khoản không đồng nghĩa bút toán được phép ghi sổ.

### 2.3. Phân biệt confidence với tính đúng

**Confidence** là điểm tin cậy do mô hình hoặc thành phần xử lý trả về theo cách định nghĩa của hệ thống. Nó không tự động là xác suất giá trị đúng. Một mô hình có thể trả confidence 0,99 nhưng vẫn sai nếu:

- Điểm confidence chưa được hiệu chỉnh theo dữ liệu thực tế.
- Loại chứng từ mới khác các mẫu đã thấy.
- Scan mờ, nghiêng, thiếu trang hoặc có nhiều bảng.
- Có nhiều số tiền cùng xuất hiện trên hóa đơn.
- Mã số thuế, số tài khoản hoặc ngày có định dạng gần giống.
- Mô hình suy đoán nội dung bị thiếu thay vì từ chối.

Do đó, **không đặt ngưỡng chỉ bằng cảm giác** kiểu “0,9 là đủ tốt”. Phải kiểm tra trên tập test có nhãn đúng và đo riêng theo trường, loại tài liệu, nhóm nhà cung cấp và hành động.

## 3. Xác định phạm vi đánh giá trước khi tạo bộ mẫu

Trước tiên, xác định rõ AI sẽ hỗ trợ **bước nào** và đầu ra được phép ảnh hưởng đến đâu.

| Mức hỗ trợ | Đầu ra AI | Tác động | Kiểm soát tối thiểu |
|---|---|---|---|
| **Hỗ trợ đọc** | Trích xuất trường và vùng bằng chứng trên trang | Tạo bản nháp | Người dùng xem tài liệu và xác nhận trường quan trọng |
| **Hỗ trợ phân loại** | Gợi ý loại chứng từ hoặc nhóm xử lý | Định tuyến hồ sơ | Kiểm tra nhãn, xử lý nhãn không chắc chắn và cho phép đổi tuyến |
| **Hỗ trợ đối chiếu** | Gợi ý NCC, PO, GR, invoice hoặc giao dịch ngân hàng tương ứng | Tạo đề xuất matching | Xác minh khóa, số lượng, giá trị, ngày và ngoại lệ |
| **Hỗ trợ hạch toán** | Gợi ý tài khoản, thuế, cost center hoặc dimension | Chuẩn bị coding draft | Rule ERP và người có quyền kế toán xác nhận |
| **Hỗ trợ quyết định** | Đề xuất duyệt, từ chối, giữ hoặc chuyển cấp | Có thể ảnh hưởng thanh toán, tín dụng và quyền | Người có thẩm quyền quyết định; hard gate không được bỏ qua |

Phải ghi rõ **AI được phép làm gì, không được phép làm gì**. Ví dụ, AI có thể điền bản nháp hóa đơn AP và đề xuất PO để đối chiếu; hệ thống chỉ tạo invoice draft sau kiểm tra kỹ thuật. Việc ghi sổ, phát hành lệnh thanh toán hoặc thay đổi thông tin ngân hàng vẫn theo workflow và thẩm quyền hiện hành.

### 3.1. Định nghĩa đơn vị đánh giá

Không dùng một mẫu số chung cho mọi metric. Tùy tác vụ, đơn vị đánh giá có thể là:

- Một **tài liệu**: phân loại đúng loại hóa đơn hay không.
- Một **trường dữ liệu**: số hóa đơn, ngày, tiền tệ, tổng thanh toán.
- Một **dòng chứng từ**: mã hàng, số lượng, đơn giá, thuế.
- Một **cặp đối chiếu**: hóa đơn này có khớp đúng PO/GR hay không.
- Một **đề xuất workflow**: gửi đúng nhóm xử lý hay không.
- Một **quyết định có rủi ro**: đề xuất có được chấp nhận theo chính sách và bằng chứng không.

Ghi rõ grain của dữ liệu để tránh báo cáo “98% chính xác” mà không biết 98% của tài liệu, trường hay hành động nào.

## 4. Thiết kế bộ mẫu có nhãn đúng (ground-truth dataset)

### 4.1. Bộ mẫu có nhãn đúng là gì?

Đây là tập tài liệu đại diện cho công việc thực tế, trong đó các trường dữ liệu hoặc kết quả xử lý đã được người có chuyên môn xác minh và gán nhãn theo quy tắc thống nhất. Mỗi mẫu cần cho biết **đáp án đúng là gì, căn cứ ở đâu và ai đã xác nhận**.

Ví dụ một hóa đơn mẫu có thể lưu:

| Trường | Nhãn đúng (ground truth) | Bằng chứng |
|---|---|---|
| Document type | SUPPLIER_INVOICE | Loại biểu mẫu và nội dung chứng từ |
| Invoice number | INV-2026-0188 | Vùng “Số hóa đơn” trên trang 1 |
| Invoice date | 2026-11-18 | Vùng ngày phát hành |
| Supplier tax ID | 0312345678 | Vùng thông tin nhà cung cấp, đối chiếu master đã xác minh |
| Currency | VND | Ký hiệu tiền tệ và điều kiện hóa đơn |
| Subtotal | 10.000.000 | Dòng cộng trước thuế |
| VAT | 1.000.000 | Dòng thuế |
| Total payable | 11.000.000 | Dòng tổng thanh toán |
| Expected action | AP_REVIEW | Cần đối chiếu PO/GR và phê duyệt trước posting |

Không nên chỉ lưu giá trị cuối cùng. Với trường quan trọng, lưu cả **vùng nguồn (page/bounding box hoặc đoạn văn bản), cách chuẩn hóa và lý do xử lý** để người kiểm tra có thể tái xác minh.

### 4.2. Các thành phần nên có trong một record

| Thành phần | Nội dung |
|---|---|
| Sample ID | Mã mẫu duy nhất, không dùng thông tin nhận dạng nhạy cảm làm ID |
| Document ID / source | Nguồn hệ thống, loại file, thời điểm tiếp nhận và phiên bản |
| Document metadata | Loại chứng từ, ngôn ngữ, pháp nhân, tiền tệ, nhà cung cấp/nhóm nguồn nếu được phép |
| Raw input | File gốc hoặc tham chiếu bảo vệ đến file; checksum để xác định phiên bản |
| Ground-truth fields | Giá trị đúng cho từng trường và trạng thái missing/not applicable |
| Evidence location | Trang, vùng ảnh, dòng hoặc đoạn làm căn cứ |
| Normalization rule | Quy tắc chuẩn hóa ngày, số, tiền tệ, mã và khoảng trắng |
| Expected classification/action | Nhãn loại tài liệu, kết quả đối chiếu hoặc tuyến xử lý đúng |
| Risk label | Mức tác động nếu trường/đề xuất sai |
| Label provenance | Người gán, người review, ngày và phiên bản hướng dẫn |
| Adjudication | Cách giải quyết bất đồng hoặc lý do mẫu bị loại |

**Missing**, **blank**, **not applicable** và **not legible** phải là các trạng thái khác nhau. Ví dụ, hóa đơn không có mã PO không giống hóa đơn có mã PO nhưng scan bị mất góc. Nếu gộp cả hai thành chuỗi rỗng, metric sẽ không phản ánh đúng hành vi mô hình.

### 4.3. Hướng dẫn gán nhãn

Trước khi gán nhãn, nhóm nghiệp vụ và kế toán cần thống nhất:

1. Tên và định nghĩa từng trường; trường nào là bắt buộc, tùy chọn hoặc không áp dụng.
2. Cách xử lý ngày tháng có nhiều định dạng, số tiền có dấu phân tách, tiền âm, phần thập phân và mã có số 0 ở đầu.
3. Nguồn có thẩm quyền khi tài liệu và master data khác nhau.
4. Quy tắc chọn giá trị khi một chứng từ có nhiều địa chỉ, nhiều mã, nhiều tổng tiền hoặc nhiều loại thuế.
5. Khi nào gán nhãn “không đọc được”, “không có” hoặc “cần chuyên gia phân xử”.
6. Kết quả đúng cho các đề xuất nghiệp vụ: đúng NCC, đúng PO/GR, đúng tài khoản hay đúng tuyến workflow.

Với các trường trọng yếu như tổng thanh toán, mã số thuế, tài khoản ngân hàng, tiền tệ và đối tượng thanh toán, nên có **hai người gán/kiểm tra độc lập** hoặc một người gán và một người có thẩm quyền xác nhận. Bất đồng phải được adjudicate và lưu lý do, không tự chọn nhãn thuận lợi cho mô hình.

### 4.4. Chọn mẫu đại diện, bao gồm cả trường hợp khó

Không chỉ lấy các hóa đơn scan đẹp của vài nhà cung cấp lớn. Bộ mẫu cần phản ánh môi trường thật:

- Các loại chứng từ, mẫu biểu, nhà cung cấp và kênh tiếp nhận.
- PDF điện tử, scan, ảnh chụp, tài liệu nhiều trang và bản sao mờ.
- Ngôn ngữ, định dạng ngày, tiền tệ và cách viết số khác nhau.
- Hóa đơn có nhiều dòng, nhiều thuế suất, chiết khấu, phí vận chuyển và phụ lục.
- Credit note, hóa đơn điều chỉnh, chứng từ thay thế, hủy và hoàn trả.
- Chứng từ thiếu trường, bị cắt góc, đóng dấu lên nội dung hoặc có chữ viết tay.
- Nhà cung cấp mới, biểu mẫu mới và thay đổi bố cục.
- Tài liệu trùng, gần trùng hoặc có cùng số tiền nhưng khác ngày/đối tượng.

Nên phân tầng theo loại chứng từ, nhóm nguồn, chất lượng ảnh, pháp nhân, ngôn ngữ và mức rủi ro. Các mẫu hiếm nhưng hậu quả lớn có thể được lấy nhiều hơn trong bộ kiểm thử chuyên biệt; khi báo cáo hiệu quả trên sản xuất, cần tách **tập mẫu cân bằng để kiểm thử tình huống khó** khỏi **tỷ lệ theo phân bố thực tế** để tránh gây hiểu nhầm.

## 5. Chia dữ liệu để đánh giá công bằng

### 5.1. Các tập dữ liệu khác nhau

| Tập | Mục đích | Cách sử dụng |
|---|---|---|
| **Train** | Học mẫu, quy tắc hoặc fine-tune mô hình nếu có | Có thể dùng để phát triển mô hình |
| **Validation** | So sánh cấu hình, prompt, pipeline và lựa chọn phiên bản | Dùng trong quá trình phát triển |
| **Calibration** | Kiểm tra và hiệu chỉnh confidence/threshold | Dùng để chọn ngưỡng chuyển người |
| **Test holdout** | Đánh giá cuối cùng trên mẫu chưa dùng để phát triển | Không dùng để điều chỉnh prompt hoặc rule sau khi xem kết quả |
| **Production monitoring sample** | Theo dõi dữ liệu và lỗi sau go-live | Lấy theo kỳ từ giao dịch thực, có quy trình gán nhãn bảo vệ |

Không bắt buộc mọi dự án phải có tỷ lệ chia cố định. Tỷ lệ phụ thuộc số mẫu, độ đa dạng và mức rủi ro. Với dữ liệu ít, có thể dùng chia theo nhóm hoặc cross-validation trong giai đoạn phát triển, nhưng vẫn cần một tập holdout độc lập đủ đại diện để quyết định nghiệm thu.

### 5.2. Tránh rò rỉ dữ liệu (data leakage)

Nếu hóa đơn của cùng một nhà cung cấp, cùng một mẫu biểu và cùng một kỳ được chia ngẫu nhiên vào cả train lẫn test, mô hình có thể nhận diện template thay vì học khả năng tổng quát. Kết quả test sẽ cao hơn thực tế khi gặp nhà cung cấp mới.

Để giảm rò rỉ:

- Chia theo **nhà cung cấp/template/nhóm tài liệu** khi phù hợp, không chỉ chia ngẫu nhiên từng file.
- Có tập test theo thời gian để mô phỏng tài liệu tương lai.
- Giữ các bản trùng/near-duplicate trong cùng một split.
- Không dùng kết quả test để sửa prompt, mapping hoặc ngưỡng rồi vẫn báo cáo đó là test độc lập.
- Ghi lại phiên bản model, prompt, OCR, preprocessing, rule và bộ dữ liệu.

### 5.3. Bộ test phải bao gồm cả trường hợp ngoài phạm vi

Mô hình cần được thử với tài liệu không thuộc danh sách được hỗ trợ, thiếu trang, file hỏng, ngôn ngữ lạ hoặc loại chứng từ không xác định. Kết quả đúng có thể là **từ chối xử lý và chuyển người**, không phải cố trích xuất mọi trường.

Một hệ thống an toàn phải biết khi nào không đủ cơ sở để trả lời. “Không chắc” là một trạng thái hợp lệ và cần được đo như một phần của chất lượng.

## 6. Đo chất lượng trích xuất

Không dùng một con số accuracy duy nhất cho mọi trường. Mỗi trường có kiểu dữ liệu, mức độ quan trọng và cách so khớp khác nhau.

### 6.1. Exact match theo trường

Với một trường như số hóa đơn, mã số thuế hoặc tổng tiền:

\[
\text{Exact-match accuracy}=
\frac{\text{Số giá trị dự đoán khớp nhãn đúng}}
{\text{Tổng số mẫu có nhãn áp dụng}}\times100\%.
\]

Trước khi so khớp, chỉ áp dụng chuẩn hóa đã được phê duyệt. Ví dụ, có thể bỏ khoảng trắng thừa ở số hóa đơn nếu quy tắc cho phép; không được xóa số 0 đầu mã định danh hoặc đổi dấu âm của số tiền chỉ để hai chuỗi khớp.

### 6.2. Document-level completeness

Một tài liệu có thể trích xuất đúng 9/10 trường nhưng trường còn lại là tổng thanh toán bị sai. Vì vậy cần đo thêm tỷ lệ tài liệu có **tất cả trường bắt buộc đúng**:

\[
\text{Document exact completeness}=
\frac{\text{Tài liệu có toàn bộ trường bắt buộc đúng}}
{\text{Tổng tài liệu kiểm thử}}\times100\%.
\]

Metric này nghiêm hơn trung bình trường, hữu ích khi một lỗi đơn lẻ có thể làm sai chứng từ.

### 6.3. Precision, recall và F1 cho phân loại/phát hiện

Với tác vụ phân loại hóa đơn, credit note, chứng từ trùng hoặc phát hiện thiếu trường:

- **Precision:** trong các trường hợp AI dự đoán là một lớp, bao nhiêu trường hợp thực sự thuộc lớp đó?
- **Recall:** trong toàn bộ trường hợp thực sự thuộc lớp đó, AI phát hiện được bao nhiêu?
- **F1:** trung bình điều hòa của precision và recall.

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}.
\]

Không chỉ nhìn accuracy khi lớp dữ liệu mất cân bằng. Ví dụ, nếu chỉ 1% chứng từ là credit note nhưng mô hình luôn dự đoán “hóa đơn thường”, accuracy có thể cao mà khả năng phát hiện credit note lại bằng 0.

### 6.4. Metric cho đề xuất matching hoặc workflow

| Tác vụ | Metric phù hợp |
|---|---|
| Ghép invoice với PO/GR | Top-1 exact match, top-k recall, tỷ lệ ghép sai được chấp nhận, tỷ lệ không đề xuất |
| Gợi ý nhà cung cấp | Precision theo vendor, tỷ lệ chọn nhầm pháp nhân/đối tượng, coverage |
| Đề xuất tài khoản/cost center | Precision theo lớp, ma trận nhầm lẫn, tỷ lệ cần sửa bởi kế toán |
| Định tuyến workflow | Tỷ lệ gửi đúng nhóm, tỷ lệ chuyển lại, thời gian xử lý và hồ sơ bị kẹt |
| Phát hiện chứng từ trùng | Precision/recall, tỷ lệ false positive gây chặn nhầm và false negative bỏ lọt |

Với matching, top-3 có chứa kết quả đúng không đủ để gọi là thành công nếu hệ thống tự chọn top-1 và tạo chứng từ. Cần đo **kết quả được chọn cuối cùng** và hậu quả của việc chọn sai.

## 7. Đánh giá confidence và coverage

### 7.1. Coverage và review rate

**Coverage** là tỷ lệ trường/tài liệu mà hệ thống tự xử lý qua ngưỡng được phép. **Review rate** là tỷ lệ được chuyển người kiểm tra.

\[
\text{Coverage}=
\frac{\text{Số dự đoán được tự chấp nhận}}
{\text{Tổng số cơ hội dự đoán}}\times100\%.
\]

\[
\text{Review rate}=
\frac{\text{Số trường hợp chuyển người}}
{\text{Tổng số trường hợp}}\times100\%.
\]

Coverage cao không đồng nghĩa chất lượng cao. Nếu tăng ngưỡng chấp nhận thấp xuống, số lượng tự động có thể tăng nhưng lỗi lọt qua cũng tăng. Mục tiêu là chọn điểm cân bằng phù hợp với rủi ro, năng lực reviewer và chi phí xử lý.

### 7.2. Precision trong nhóm tự chấp nhận

Metric quan trọng khi tự động bỏ qua bước kiểm tra là:

\[
\text{Auto-accept precision}=
\frac{\text{Số dự đoán được tự chấp nhận và thực sự đúng}}
{\text{Tổng số dự đoán được tự chấp nhận}}\times100\%.
\]

Đối với trường tiền, thuế, tài khoản ngân hàng hoặc pháp nhân, precision phải được đặt ở mức rất cao theo khẩu vị rủi ro và chính sách. Ngay cả khi metric đạt, tổ chức vẫn có thể yêu cầu người có thẩm quyền duyệt trước khi posting hoặc thanh toán.

### 7.3. Kiểm tra calibration

Nếu mô hình trả confidence 0,95 cho 100 dự đoán, nhóm dự đoán đó có thực sự đúng khoảng 95% hay không? Để kiểm tra, chia dự đoán thành các bucket confidence và so với tỷ lệ đúng quan sát:

| Bucket confidence | Số dự đoán | Số đúng | Tỷ lệ đúng quan sát |
|---|---:|---:|---:|
| 0,70–0,79 | 100 | 72 | 72% |
| 0,80–0,89 | 100 | 84 | 84% |
| 0,90–0,94 | 100 | 91 | 91% |
| 0,95–0,98 | 100 | 95 | 95% |
| 0,99–1,00 | 100 | 97 | 97% |

Đây là dữ liệu minh họa cho một mô hình có calibration tương đối phù hợp ở các bucket nhưng nhóm 0,99–1,00 vẫn có lỗi. Confidence cao không thể thay thế kiểm tra nghiệp vụ. Nếu bucket 0,99 chỉ đúng 90%, hệ thống đang quá tự tin và cần hiệu chỉnh hoặc hạ mức tự động.

Có thể sử dụng reliability diagram, expected calibration error hoặc Brier score khi phù hợp, nhưng cần hiểu cách tính và quy mô mẫu. Không dùng một metric calibration tổng hợp để che trường hiếm nhưng rủi ro cao.

## 8. Xác định ngưỡng chuyển người kiểm tra

Ngưỡng cần được đặt theo **trường dữ liệu, loại chứng từ, loại hành động và mức hậu quả**. Một ngưỡng chung cho toàn tài liệu thường không đủ.

### 8.1. Ba vùng quyết định tham khảo

| Vùng | Điều kiện | Hành động |
|---|---|---|
| **Đủ điều kiện xử lý tự động trong phạm vi cho phép** | Confidence đạt ngưỡng của trường/tác vụ; kiểm tra quy tắc và điều kiện hard gate đều đạt | Chuyển sang bước kế tiếp được ủy quyền, thường là tạo draft hoặc định tuyến |
| **Cần người kiểm tra** | Confidence dưới ngưỡng tự động, dữ liệu mâu thuẫn, rule cảnh báo hoặc tác vụ có rủi ro cần phê duyệt | Đưa vào review queue, hiển thị tài liệu và bằng chứng |
| **Không thể xử lý/ngoài phạm vi** | File lỗi, loại tài liệu không hỗ trợ, thiếu trường bắt buộc hoặc không xác định được nguồn | Chuyển nhóm xử lý ngoại lệ, yêu cầu bổ sung hoặc từ chối an toàn |

Có thể dùng hai ngưỡng để tạo vùng giữa:

- Trên ngưỡng cao: đủ điều kiện tự động cho tác vụ rủi ro thấp đã được phê duyệt.
- Giữa ngưỡng thấp và cao: bắt buộc review.
- Dưới ngưỡng thấp: từ chối trích xuất/định tuyến vào nhóm xử lý ngoại lệ.

Không bắt buộc mọi bài toán phải có hai ngưỡng; điều quan trọng là trạng thái **không chắc chắn** được xử lý rõ và không tự động biến thành “đúng”.

### 8.2. Ví dụ ngưỡng theo trường

Các ngưỡng dưới đây chỉ là **giả định thiết kế ban đầu**, không phải chuẩn chung:

| Trường/tác vụ | Mức rủi ro | Ngưỡng gợi ý để xem xét | Điều kiện bổ sung |
|---|---|---:|---|
| Loại tài liệu để đưa vào hàng đợi | Thấp–trung bình | ≥ 0,98 | Nếu không chắc thì vào hàng đợi phân loại thủ công |
| Số hóa đơn | Trung bình | ≥ 0,995 | Kiểm tra trùng theo NCC, số, ngày và giá trị |
| Ngày hóa đơn | Trung bình–cao | ≥ 0,995 | Kiểm tra định dạng, kỳ kế toán và ngày không hợp lệ |
| Mã số thuế/NCC | Cao | ≥ 0,999 | Đối chiếu master data; sai pháp nhân phải chuyển người |
| Tổng thanh toán/thuế | Cao | ≥ 0,999 hoặc review bắt buộc | Kiểm tra số học, tiền tệ, PO/GR và dung sai |
| Tài khoản ngân hàng nhận tiền | Rất cao | Không tự động thay đổi | Người có thẩm quyền xác minh độc lập |
| Đề xuất tài khoản GL | Cao | Theo ngưỡng đã kiểm chứng | Posting rule/COA validation và kế toán duyệt |
| Đề xuất duyệt thanh toán | Rất cao | Không dùng confidence làm phê duyệt | Workflow phê duyệt đúng hạn mức và SoD |

Ngưỡng chỉ có ý nghĩa khi confidence được hiệu chỉnh trên dữ liệu đại diện. Một giá trị 0,999 từ mô hình chưa calibration không chứng minh sai số chỉ 0,1%.

### 8.3. Hard gate không phụ thuộc confidence

Ngay cả khi AI rất tự tin, phải chuyển người hoặc chặn xử lý nếu:

- NCC/khách hàng không khớp master hoặc có nhiều hồ sơ tương tự.
- Số hóa đơn trùng hoặc gần trùng với chứng từ đã có.
- PO, GR và invoice lệch số lượng/đơn giá/tiền tệ vượt dung sai.
- Tổng tiền không khớp phép tính subtotal + tax + phí − chiết khấu theo quy tắc.
- Tài khoản ngân hàng của NCC vừa thay đổi hoặc chưa được xác minh độc lập.
- Chứng từ có dấu hiệu sửa, thiếu trang, chữ ký không xác định hoặc trường bắt buộc bị che.
- Kỳ kế toán đã đóng, pháp nhân không đúng hoặc người dùng không đủ quyền.
- Giá trị vượt hạn mức phê duyệt hoặc giao dịch thuộc loại phải duyệt kép.
- AI đưa ra đề xuất ngoài danh sách cho phép hoặc có xung đột giữa các nguồn dữ liệu.

**Confidence không được ghi đè hard gate.** Đây là nguyên tắc quan trọng nhất khi AI tham gia quy trình tài chính và ERP.

## 9. Ví dụ định lượng: đánh giá bộ test hóa đơn

Giả sử nhóm dự án có **200 hóa đơn** đã được kế toán gán nhãn và adjudicate. Đây là tập test holdout, không dùng để tinh chỉnh mô hình. Các ngưỡng ban đầu được đặt theo từng trường:

| Trường | Điều kiện tự chấp nhận thử nghiệm | Số mẫu đạt ngưỡng | Đúng trong nhóm đạt ngưỡng | Auto-accept precision | Coverage |
|---|---|---:|---:|---:|---:|
| Loại chứng từ | Confidence ≥ 0,98 | 198 | 198 | 100,00% | 99,00% |
| Số hóa đơn | Confidence ≥ 0,98 | 190 | 188 | 98,95% | 95,00% |
| Ngày hóa đơn | Confidence ≥ 0,98 | 196 | 194 | 98,98% | 98,00% |
| Tổng thanh toán | Confidence ≥ 0,995 | 160 | 158 | 98,75% | 80,00% |

Ví dụ tính cho tổng thanh toán:

\[
\text{Precision}=\frac{158}{160}\times100\%=98{,}75\%.
\]

\[
\text{Coverage}=\frac{160}{200}\times100\%=80\%.
\]

Hai trong 160 giá trị tổng thanh toán được mô hình tự tin dự đoán nhưng sai. Nếu tiêu chí được duyệt là auto-accept precision tối thiểu **99,9%** cho trường này, mô hình **không đạt**. Không được kết luận đạt chỉ vì coverage 80% hoặc confidence threshold 0,995.

Với số hóa đơn, 188/190 = **98,95%**; nếu mục tiêu là 99,5%, cũng chưa đạt. Loại chứng từ có 198/198 đúng trong nhóm tự chấp nhận nhưng chỉ có 200 mẫu; cần thêm dữ liệu đa dạng và theo dõi thực tế trước khi cho phép tác động lớn hơn. Kết quả 100% trên một mẫu nhỏ không chứng minh không có lỗi.

### 9.1. Quyết định từ ví dụ

- Cho phép AI **đề xuất loại chứng từ** và định tuyến vào hàng đợi tương ứng; vẫn có đường chuyển người nếu loại tài liệu không rõ.
- Dùng các trường số hóa đơn, ngày và tổng thanh toán để **điền bản nháp**, hiển thị bằng chứng và yêu cầu reviewer xác nhận theo chính sách.
- Chưa cho tự động chấp nhận trường tổng thanh toán hoặc dùng kết quả để ghi sổ chỉ dựa trên confidence.
- Bổ sung mẫu sai thuộc nhóm nhà cung cấp, mẫu biểu hoặc scan gây nhầm; cải thiện pipeline và đánh giá lại trên tập calibration mới.
- Giữ test holdout độc lập; sau thay đổi mô hình phải có tập test mới hoặc quy trình đánh giá lại được quản lý phiên bản.

### 9.2. Không tính review rate chỉ từ một trường

Một hóa đơn có thể có nhiều trường. Nếu chỉ cần một trường bắt buộc không đạt ngưỡng thì toàn tài liệu phải chuyển người, review rate cấp tài liệu sẽ cao hơn review rate của từng trường. Cần đo riêng:

- Tỷ lệ trường phải review.
- Tỷ lệ tài liệu cần review vì ít nhất một trường trọng yếu.
- Tỷ lệ tài liệu phải chuyển nhóm ngoại lệ.
- Tỷ lệ tài liệu được chấp nhận sau review mà không sửa.
- Tỷ lệ lỗi còn lọt sau review và sau posting.

Không lấy coverage của trường dễ như loại chứng từ làm coverage chung của cả quy trình AP.

## 10. Kiểm tra chéo bằng quy tắc nghiệp vụ

AI có thể đọc được một giá trị nhưng ERP vẫn cần kiểm tra giá trị đó có hợp lệ với master data và chứng từ liên quan không. Kết hợp **AI extraction + deterministic validation + human approval** thường đáng tin cậy hơn việc chỉ dựa vào mô hình.

### 10.1. Kiểm tra số học

Ví dụ hóa đơn:

\[
\text{Total}=\text{Subtotal}+\text{Tax}+\text{Fees}-\text{Discount}
\]

Phép kiểm tra phải theo quy tắc làm tròn, loại thuế, tiền tệ và cách trình bày của chứng từ. Không phải hóa đơn nào cũng có đúng một dòng thuế hoặc một dòng phí; rule phải hỗ trợ trường hợp hợp lệ và chuyển ngoại lệ.

### 10.2. Kiểm tra với master và chứng từ ERP

| Kiểm tra | Điều kiện | Hành động khi không khớp |
|---|---|---|
| NCC | Mã số thuế/tên/địa chỉ khớp hồ sơ đã xác minh | Chuyển người nếu nhiều kết quả hoặc khác pháp nhân |
| PO | PO tồn tại, được duyệt, đúng NCC và còn hiệu lực | Không tự ghép nếu PO không hợp lệ |
| GR | Receipt tồn tại, số lượng và trạng thái nhận phù hợp | Đưa vào matching exception |
| Giá/tiền | Đơn giá, tiền tệ, thuế và tổng nằm trong dung sai đã duyệt | Giữ invoice draft, yêu cầu reviewer |
| Duplicate | Số hóa đơn, NCC, ngày, tổng và fingerprint tài liệu | Chặn hoặc review khi có khả năng trùng |
| Kỳ kế toán | Posting date thuộc kỳ mở và đúng quy tắc | Chuyển kế toán xử lý |
| Dimension | BU, cost center, project và legal entity hợp lệ | Không tự điền dimension thiếu bằng giá trị tùy tiện |

### 10.3. AI gợi ý tài khoản không thay thế account determination

Nếu AI đọc mô tả hàng hóa và đề xuất tài khoản 1561, ERP vẫn phải áp dụng COA, item group, valuation class, pháp nhân và posting rules đã được phê duyệt. AI có thể hỗ trợ phân loại hoặc đưa ra ứng viên; **quy tắc kế toán chính thức vẫn do cấu hình và người có thẩm quyền quản lý**.

Tương tự, AI gợi ý cost center dựa trên mô tả không được tự ghi đè cost center lấy từ đơn mua hoặc master đã xác nhận nếu không có quyền và quy trình override.

## 11. Thiết kế quy trình human-in-the-loop

### 11.1. Luồng xử lý tham khảo

~~~mermaid
flowchart TD
  A["Tiếp nhận tài liệu"] --> B["Kiểm tra file, quyền và nguồn"]
  B --> C["Phân loại / OCR / trích xuất"]
  C --> D["Gắn confidence và vùng bằng chứng"]
  D --> E["Kiểm tra master, số học, duplicate, PO/GR và policy"]
  E --> F{"Đạt ngưỡng và không vi phạm hard gate?"}
  F -- "Có, tác vụ được phép" --> G["Tạo draft / định tuyến trong phạm vi"]
  F -- "Không" --> H["Review queue theo loại lỗi và rủi ro"]
  H --> I["Reviewer xem file, giá trị, bằng chứng và cảnh báo"]
  I --> J{"Đủ căn cứ?"}
  J -- "Không" --> K["Escalate / yêu cầu bổ sung / từ chối"]
  J -- "Có" --> L["Xác nhận hoặc sửa giá trị"]
  G --> M["Workflow ERP và phê duyệt theo thẩm quyền"]
  L --> M
  M --> N["Posting/đối soát theo rule ERP"]
  N --> O["Lưu audit, kết quả và feedback đã kiểm duyệt"]
~~~

Sơ đồ thể hiện nguyên tắc; không phải mọi tài liệu đều được tự động đi từ G đến posting. Đối với chứng từ tài chính, nhánh tạo draft và workflow phê duyệt thường là giới hạn an toàn phù hợp hơn.

### 11.2. Review queue cần hiển thị gì?

Reviewer nên thấy cùng lúc:

- Tài liệu gốc, trang và vùng bằng chứng.
- Giá trị AI dự đoán, giá trị chuẩn hóa và confidence.
- Giá trị từ master/ERP hoặc chứng từ liên quan.
- Quy tắc validation đạt/không đạt và lý do.
- Trường nào được tự điền, trường nào bắt buộc xác nhận.
- Lịch sử sửa, người trước đó đã review và trạng thái workflow.

Không chỉ hiển thị một con số confidence. Người dùng cần hiểu **vì sao** tài liệu bị chuyển người và cần kiểm tra điều gì.

### 11.3. Phân loại hàng đợi theo nguyên nhân

| Queue | Ví dụ | Nhóm xử lý |
|---|---|---|
| Low confidence | Không đọc rõ số hóa đơn hoặc ngày | AP/document operator |
| Master mismatch | Không khớp mã số thuế hoặc NCC | Master data owner/Procurement |
| PO/GR mismatch | Sai số lượng, giá hoặc chưa có receipt | Procurement/Warehouse/AP |
| Tax exception | Thuế suất hoặc điều kiện thuế không rõ | Tax/Finance |
| Duplicate suspected | Cùng NCC, số hóa đơn hoặc fingerprint gần giống | AP/control |
| Payment-sensitive | Tài khoản ngân hàng thay đổi, số tiền vượt hạn mức | Treasury/approver độc lập |
| Unsupported document | File hỏng, loại mới, thiếu trang | Document operations/process owner |

### 11.4. Người kiểm tra có thể sửa, nhưng phải lưu vết

Khi reviewer sửa giá trị AI:

- Lưu giá trị AI ban đầu và giá trị sau sửa.
- Lưu người sửa, thời gian, lý do và vùng bằng chứng.
- Ghi rõ lỗi thuộc OCR, extraction, normalization, master mapping hay policy.
- Không tự động dùng một lần sửa làm nhãn đúng để huấn luyện lại mà chưa kiểm tra chất lượng.
- Với trường rủi ro cao, có thể yêu cầu người thứ hai xác nhận hoặc kiểm tra theo mẫu.

## 12. Xác định reviewer và mức phê duyệt

Không phải mọi trường đều cần cùng một người kiểm tra. Phân công theo bản chất nghiệp vụ và thẩm quyền:

| Loại vấn đề | Reviewer/owner phù hợp | Quyền quyết định |
|---|---|---|
| Số hóa đơn/ngày/định dạng | AP/document operator | Sửa dữ liệu draft theo quyền |
| NCC/pháp nhân/mã số thuế | Master data owner, Procurement hoặc Finance | Xác nhận/đề nghị cập nhật master |
| Số lượng nhận/PO/GR | Warehouse và Procurement | Xác nhận nghiệp vụ nhận hàng |
| Thuế và điều kiện hóa đơn | Kế toán thuế/Finance | Chấp nhận theo chính sách và quy định |
| Tài khoản GL/dimension | Kế toán phụ trách/controller | Xác nhận coding theo COA và rule |
| Tài khoản ngân hàng/payment | Treasury và approver độc lập | Xác minh thay đổi và phê duyệt thanh toán |
| Workflow vượt hạn mức | Process owner/approver theo DOA | Quyết định trong phạm vi ủy quyền |

**Người kiểm tra nội dung không mặc nhiên là người có quyền phê duyệt thanh toán.** Phân tách nhiệm vụ (SoD), hạn mức phê duyệt và quyền posting phải tiếp tục được thực thi bởi ERP workflow.

## 13. Thiết kế ngưỡng theo chi phí sai và năng lực review

Ngưỡng không chỉ phụ thuộc accuracy. Nó còn phụ thuộc chi phí của một lỗi, chi phí kiểm tra thủ công, lượng tài liệu và khả năng xử lý của đội vận hành.

### 13.1. Cân bằng false accept và human review

- **False accept:** dự đoán sai nhưng vượt ngưỡng và được tự chấp nhận.
- **False reject/escalation:** dự đoán đúng nhưng confidence thấp nên chuyển người.
- **Review cost:** thời gian và chi phí nhân sự để kiểm tra.
- **Error cost:** thiệt hại hoặc chi phí sửa sai nếu giá trị sai lọt qua.

Với tổng tiền hóa đơn, một false accept có thể dẫn đến ghi sai AP, trả thừa hoặc sai thuế. Với phân loại tài liệu vào hàng đợi, một false accept có thể chỉ làm tài liệu đi sai nhóm và được sửa trước posting. Vì vậy, cùng confidence 0,98 nhưng hành động tự động được phép có thể khác nhau.

### 13.2. Ví dụ về tải review

Giả sử mỗi tháng có **10.000 hóa đơn**. Nếu ngưỡng và rule hiện tại khiến 25% tài liệu cần người kiểm tra:

\[
10.000\times25\%=2.500\text{ hóa đơn/tháng cần review}.
\]

Nếu mỗi hồ sơ cần trung bình 3 phút, tổng tải:

\[
2.500\times3=7.500\text{ phút}=125\text{ giờ/tháng}.
\]

Đây là ước tính tải, không phải lý do để hạ ngưỡng an toàn. Nếu reviewer không đủ công suất, cần tăng nguồn lực, cải thiện chất lượng scan, chuẩn hóa biểu mẫu, bổ sung master data hoặc chia queue theo mức rủi ro. Không tự động nới ngưỡng cho trường trọng yếu chỉ để giảm backlog.

### 13.3. Chọn ngưỡng bằng dữ liệu và quyết định được phê duyệt

Quy trình đề xuất:

1. Chọn mục tiêu precision tối thiểu cho từng trường/tác vụ theo hậu quả.
2. Trên tập calibration, tính precision và coverage tại nhiều ngưỡng.
3. Loại các ngưỡng không đạt mục tiêu lỗi hoặc vi phạm hard gate.
4. So sánh lượng review còn lại với năng lực và SLA.
5. Chọn ngưỡng, người phê duyệt và ngày hiệu lực.
6. Xác nhận trên test holdout độc lập; nếu không đạt, không bật tự động.
7. Theo dõi false accept, review rate và lỗi sau posting khi chạy thật.

Ngưỡng phải được quản lý theo phiên bản. Không chỉnh ngưỡng trực tiếp trong production mà không có change request, test và phê duyệt.

## 14. Quản trị dữ liệu, bảo mật và audit

Chứng từ ERP thường chứa thông tin tài chính, dữ liệu cá nhân, thông tin ngân hàng, giá hợp đồng và bí mật thương mại. Dùng AI không làm giảm yêu cầu bảo vệ dữ liệu.

### 14.1. Kiểm soát dữ liệu

- Chỉ sử dụng tài liệu có cơ sở xử lý và quyền truy cập phù hợp.
- Che hoặc giảm thiểu dữ liệu không cần thiết khi tạo bộ mẫu phát triển.
- Phân tách dữ liệu production, bộ mẫu kiểm thử và môi trường thử nghiệm.
- Kiểm soát vị trí lưu trữ, truyền dữ liệu, retention và xóa dữ liệu theo chính sách.
- Không đưa credential, token hoặc thông tin bí mật vào prompt, log hoặc bộ mẫu không được bảo vệ.
- Giới hạn người xem tài liệu và vùng bằng chứng theo pháp nhân, vai trò và mục đích.

### 14.2. Audit trail cần lưu

Mỗi lần xử lý cần có:

- Document ID, nguồn, thời điểm nhận và checksum/phiên bản.
- Model/provider/version, prompt/configuration version nếu có.
- Kết quả extraction/classification và confidence theo trường.
- Phiên bản normalization, validation rule và threshold.
- Kết quả kiểm tra tự động, hard gate và lý do chuyển người.
- Giá trị reviewer sửa, người sửa, người duyệt và timestamp.
- Journal/document ID cuối cùng trong ERP nếu đã tạo.
- Lịch sử retry, lỗi, escalation và quyết định ngoại lệ.

Audit trail phải đủ để trả lời: **AI đã thấy tài liệu nào, dự đoán gì, theo phiên bản nào, quy tắc nào đã chạy, ai sửa/duyệt và kết quả cuối cùng là gì?**

### 14.3. Kiểm soát truy cập và SoD

Người phát triển mô hình không nên tự sửa nhãn production và tự phê duyệt kết quả kiểm thử. Người review chứng từ không mặc nhiên được thay đổi COA, master NCC hoặc tài khoản ngân hàng. Người vận hành workflow không được tự cấp quyền thanh toán vượt hạn mức. Các quyền này cần được phân tách và ghi log.

## 15. Theo dõi sau go-live và phát hiện drift

Chất lượng mô hình có thể giảm khi nhà cung cấp đổi mẫu hóa đơn, doanh nghiệp mở pháp nhân mới, quy định thay đổi hoặc chất lượng scan khác đi. Kết quả test trước go-live không bảo đảm mô hình luôn tốt.

### 15.1. KPI vận hành

| KPI | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Field exact-match accuracy | Độ đúng theo từng trường trên mẫu đã review | Tìm trường yếu và nhóm tài liệu gây lỗi |
| Auto-accept precision | Tỷ lệ đúng trong phần tự chấp nhận | Kiểm soát rủi ro tự động |
| Coverage | Tỷ lệ được xử lý qua ngưỡng | Đo mức tự động hóa |
| Human review rate | Tỷ lệ phải chuyển người | Lập năng lực và SLA |
| Exception rate | Tỷ lệ không xử lý được hoặc vi phạm rule | Theo dõi chất lượng đầu vào và thay đổi nguồn |
| Correction rate | Tỷ lệ reviewer sửa giá trị AI | Phân tích loại lỗi và ưu tiên cải thiện |
| Downstream posting error | Lỗi sau khi tạo chứng từ/posting | Đo kết quả nghiệp vụ thực |
| Duplicate/false match rate | Ghép trùng hoặc nhầm đối tượng | Bảo vệ AP/AR và tích hợp |
| Review turnaround time | Thời gian từ đưa queue đến xử lý | Theo dõi backlog và trải nghiệm người dùng |

Phải đo cả **chất lượng mô hình** và **chất lượng quy trình**. Một mô hình có thể extraction tốt nhưng workflow vẫn tắc vì thiếu reviewer; ngược lại, reviewer có thể sửa nhiều lỗi nhưng dashboard chỉ báo số hồ sơ hoàn thành.

### 15.2. Dấu hiệu drift

- Tỷ lệ confidence cao nhưng reviewer sửa tăng.
- Tỷ lệ file không đọc được hoặc trường thiếu tăng.
- Nhà cung cấp/mẫu biểu mới chiếm tỷ lệ lớn.
- Tỷ lệ mismatch NCC, PO/GR hoặc tax code tăng.
- Review rate tăng đột biến hoặc giảm bất thường sau thay đổi threshold.
- Một nhóm pháp nhân, ngôn ngữ, tiền tệ hoặc loại chứng từ có lỗi cao hơn mặt bằng.
- Model, OCR, prompt, integration hoặc master data vừa thay đổi.

Khi có drift, có thể hạ phạm vi tự động, chuyển nhiều hồ sơ hơn sang người, lấy mẫu kiểm tra bổ sung, cập nhật bộ nhãn và đánh giá lại. Không tự học trực tiếp từ mọi thao tác sửa của người dùng mà không có kiểm duyệt, vì thao tác sửa cũng có thể sai.

## 16. Quy trình triển khai đánh giá AI trong dự án ERP

### Bước 1. Chọn quy trình và phạm vi chứng từ

Chọn một use case cụ thể như hóa đơn AP hoặc chứng từ giao nhận. Ghi volume, loại tài liệu, pháp nhân, hệ thống nguồn, người dùng và tác động nếu sai. Không bắt đầu bằng yêu cầu chung “đưa AI vào xử lý chứng từ”.

### Bước 2. Chốt đầu ra và giới hạn hành động

Quy định AI chỉ trích xuất, phân loại, đề xuất matching, đề xuất coding hay được phép tạo draft. Xác định hành động nào luôn cần người duyệt.

### Bước 3. Tạo bộ mẫu và hướng dẫn gán nhãn

Thu thập mẫu đại diện, xử lý quyền riêng tư, gán nhãn độc lập cho trường trọng yếu, adjudicate và version bộ dữ liệu.

### Bước 4. Chia train/validation/calibration/test

Chia theo vendor/template/thời gian phù hợp, giữ test holdout độc lập và có nhóm ngoài phạm vi.

### Bước 5. Chạy baseline và đo metric

Đo exact match, document completeness, precision/recall, coverage, auto-accept precision, calibration và downstream validation theo từng trường/tác vụ.

### Bước 6. Chọn threshold và hard gate

Chọn mục tiêu precision, ngưỡng theo trường, điều kiện không tự động và queue xử lý. Chủ nghiệp vụ, kế toán, kiểm soát và IT phê duyệt theo phạm vi.

### Bước 7. Tích hợp ERP và thiết kế human review

Thiết kế draft, queue, quyền reviewer, audit trail, validation, retry, error handling và liên kết chứng từ. AI không bỏ qua workflow phê duyệt hiện có.

### Bước 8. SIT/UAT và pilot có giám sát

Test happy path, lỗi scan, trường thiếu, duplicate, master mismatch, PO/GR variance, quyền và retry. Pilot ở phạm vi giới hạn; reviewer xác nhận mọi trường quan trọng.

### Bước 9. Nghiệm thu và mở rộng

Chỉ mở rộng khi đạt metric, hard gate, SLA, năng lực reviewer, audit và yêu cầu bảo vệ dữ liệu. Theo dõi sau go-live, có điều kiện rollback threshold/model về chế độ review thủ công.

## 17. Bộ kiểm thử SIT/UAT và tiêu chí nghiệm thu

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| **AI-DOC-01** | Hóa đơn chuẩn, scan rõ | Trích xuất đúng trường và vùng bằng chứng |
| **AI-DOC-02** | Hóa đơn nhiều trang | Liên kết đúng trang, tổng và dòng chi tiết |
| **AI-DOC-03** | Scan mờ/thiếu góc | Confidence giảm hoặc chuyển người; không tự suy đoán |
| **AI-DOC-04** | Số tiền âm/credit note | Nhận diện đúng loại và dấu theo quy tắc |
| **AI-DOC-05** | Nhiều ngày/nhiều tổng tiền trên một tài liệu | Chọn đúng trường theo định nghĩa; trường mơ hồ chuyển review |
| **AI-DOC-06** | Tiền tệ hoặc định dạng ngày mới | Chuẩn hóa đúng hoặc từ chối an toàn |
| **AI-DOC-07** | Nhà cung cấp mới | Không tự gán nhầm master; chuyển xác minh |
| **AI-DOC-08** | Hóa đơn trùng hoặc gần trùng | Phát hiện/đưa review, không tạo AP trùng |
| **AI-DOC-09** | Tổng tiền không khớp subtotal + tax + fee − discount | Rule validation báo lỗi và giữ draft |
| **AI-DOC-10** | PO/GR lệch số lượng hoặc giá | Không tự match/approve vượt dung sai |
| **AI-DOC-11** | Confidence dưới ngưỡng | Đưa đúng queue và hiển thị lý do |
| **AI-DOC-12** | Confidence cao nhưng vi phạm hard gate | Vẫn chặn/chuyển người |
| **AI-DOC-13** | Reviewer sửa giá trị | Lưu before/after, người sửa, lý do và timestamp |
| **AI-DOC-14** | Reviewer không đủ quyền | Không thể duyệt hoặc posting |
| **AI-DOC-15** | Retry cùng Document ID/event ID | Không tạo draft/journal trùng |
| **AI-DOC-16** | Model/prompt/threshold version thay đổi | Audit được phiên bản và kết quả test tương ứng |
| **AI-DOC-17** | Tài liệu ngoài phạm vi/ngôn ngữ không hỗ trợ | Từ chối an toàn và chuyển queue ngoại lệ |
| **AI-DOC-18** | Báo cáo sau pilot | Tính đúng metric theo trường, coverage, review rate và lỗi sau posting |

### Tiêu chí nghiệm thu đề xuất

- Bộ mẫu có nhãn đúng được chủ nghiệp vụ/kế toán xác nhận, có hướng dẫn, phiên bản và nguồn.
- Train/validation/calibration/test được tách phù hợp; không có rò rỉ rõ ràng giữa các nhóm tài liệu.
- Metric được báo cáo riêng theo trường, loại chứng từ, tác vụ và nhóm rủi ro.
- Ngưỡng tự động đạt mục tiêu precision đã duyệt trên test holdout; nếu không đạt thì giữ human review.
- Hard gate hoạt động bất kể confidence.
- Trường và đề xuất được chuyển đúng queue; reviewer có bằng chứng và quyền phù hợp.
- Không tự động ghi sổ, thanh toán hoặc thay đổi master vượt quá phạm vi đã được phê duyệt.
- Audit trail lưu model/version, confidence, rule, threshold, người sửa/duyệt và kết quả cuối.
- Quyền truy cập, retention, xử lý dữ liệu và nhà cung cấp AI được đánh giá theo chính sách.
- Có KPI, cảnh báo drift, owner vận hành và quy trình giảm mức tự động khi chất lượng suy giảm.

## 18. Những lỗi thường gặp khi đánh giá AI chứng từ

**1. Chỉ demo vài hóa đơn đẹp.** Demo không đại diện cho nhà cung cấp mới, scan xấu, credit note hoặc chứng từ nhiều trang. Cần bộ test có phân tầng.

**2. Dùng accuracy tổng cho mọi trường.** Sai số hóa đơn và sai tổng thanh toán có hậu quả khác nhau. Đo field-level và document-level.

**3. Coi confidence là xác suất đúng.** Phải kiểm tra calibration trên dữ liệu độc lập; confidence cao vẫn có thể sai.

**4. Chọn ngưỡng trước khi xác định chi phí sai.** Ngưỡng phải dựa trên hậu quả, mục tiêu precision, năng lực review và chính sách.

**5. Để dữ liệu cùng nhà cung cấp xuất hiện cả train và test một cách không kiểm soát.** Kết quả có thể quá lạc quan do rò rỉ template.

**6. Gộp missing, blank và unreadable.** Các trạng thái này có ý nghĩa khác nhau và cần nhãn riêng.

**7. Cho AI tự ghi sổ hoặc thanh toán chỉ vì confidence cao.** Cần rule ERP, hard gate, workflow và người có thẩm quyền.

**8. Không lưu vùng bằng chứng.** Reviewer không thể xác minh AI đọc từ đâu; audit và sửa lỗi khó thực hiện.

**9. Huấn luyện lại từ mọi lần người dùng sửa.** Người dùng có thể sửa sai hoặc chọn giá trị theo thói quen. Feedback phải được kiểm duyệt.

**10. Không theo dõi drift sau go-live.** Mẫu chứng từ và dữ liệu thay đổi; metric ban đầu có thể không còn đại diện.

**11. Không tính review rate ở cấp tài liệu.** Một trường không đạt ngưỡng có thể khiến toàn bộ hóa đơn phải review; coverage theo trường không phản ánh tải thật.

**12. Đánh giá mô hình nhưng bỏ qua workflow.** Một dự đoán tốt vẫn có thể tạo lỗi nếu retry trùng, queue sai, phân quyền sai hoặc posting sai thời điểm.

## 19. Bài tập vận dụng

### Đề bài

Một doanh nghiệp muốn dùng AI để trích xuất hóa đơn nhà cung cấp và tạo AP draft. Nhóm dự án có **200 hóa đơn** đã gán nhãn đúng, dùng làm test holdout. Kết quả trong nhóm dự đoán vượt ngưỡng như sau:

| Trường | Ngưỡng thử nghiệm | Số mẫu vượt ngưỡng | Số mẫu đúng |
|---|---:|---:|---:|
| Loại chứng từ | 0,98 | 198 | 198 |
| Số hóa đơn | 0,98 | 190 | 188 |
| Ngày hóa đơn | 0,98 | 196 | 194 |
| Tổng thanh toán | 0,995 | 160 | 158 |

Chính sách dự án yêu cầu **auto-accept precision tối thiểu 99,9%** cho tổng thanh toán. Việc ghi sổ AP vẫn phải tuân theo quy trình kiểm soát hiện hành. Có hard gate khi NCC không khớp master, hóa đơn trùng, PO/GR sai lệch vượt dung sai hoặc tài khoản ngân hàng NCC vừa thay đổi.

**Yêu cầu:**

1. Tính auto-accept precision và coverage cho số hóa đơn, ngày và tổng thanh toán.
2. Xác định trường nào đạt mục tiêu 99,9% cho tổng thanh toán.
3. Đề xuất phạm vi AI được phép làm trong giai đoạn đầu.
4. Nêu cách xử lý một hóa đơn có confidence tổng thanh toán 0,999 nhưng PO/GR mismatch.
5. Đề xuất tối thiểu năm trường dữ liệu cần lưu trong audit trail.
6. Nêu cách kiểm tra xem bộ test có đại diện và không bị data leakage.

### Gợi ý tự đối chiếu

| Trường | Precision | Coverage |
|---|---:|---:|
| Số hóa đơn | 188/190 = **98,95%** | 190/200 = **95%** |
| Ngày hóa đơn | 194/196 = **98,98%** | 196/200 = **98%** |
| Tổng thanh toán | 158/160 = **98,75%** | 160/200 = **80%** |

Tổng thanh toán **không đạt** mục tiêu 99,9%. AI có thể điền AP draft, đề xuất loại chứng từ và cung cấp vùng bằng chứng; trường tiền và các hard gate vẫn cần review/validation theo chính sách. Confidence 0,999 không cho phép bỏ qua PO/GR mismatch; tài liệu phải vào queue đối chiếu.

Audit trail nên lưu Document ID/checksum, model và prompt version, giá trị/confidence theo trường, vùng bằng chứng, validation result, threshold version, người sửa/duyệt, timestamp và ERP document/journal ID nếu đã tạo.

Để kiểm tra tính đại diện, so sánh phân bố test với production theo vendor/template, loại tài liệu, ngôn ngữ, chất lượng scan, tiền tệ và pháp nhân; giữ near-duplicate trong cùng split; thử tập theo thời gian và nhà cung cấp chưa xuất hiện trong train; không dùng holdout để tinh chỉnh rồi vẫn báo cáo như test độc lập.

## 20. Checklist trước khi nghiệm thu AI hỗ trợ chứng từ

- [ ] Use case, phạm vi, loại chứng từ và hành động AI được phép đã được xác định.
- [ ] Đơn vị đánh giá là tài liệu, trường, dòng, cặp matching hay quyết định đã rõ.
- [ ] Bộ mẫu có nhãn đúng có hướng dẫn, bằng chứng, provenance và adjudication.
- [ ] Missing, blank, not applicable và unreadable được phân biệt.
- [ ] Mẫu đại diện cả chứng từ thường, ngoại lệ, scan xấu, nhà cung cấp mới và trường hợp hiếm rủi ro cao.
- [ ] Train, validation, calibration và test được tách; tránh rò rỉ vendor/template và near-duplicate.
- [ ] Metric theo trường/tác vụ gồm exact match, precision/recall, coverage, auto-accept precision và document completeness.
- [ ] Confidence đã được kiểm tra calibration; không mặc định confidence là xác suất đúng.
- [ ] Threshold theo trường và hành động được phê duyệt; hard gate không phụ thuộc confidence.
- [ ] Human-review queue hiển thị tài liệu, vùng bằng chứng, giá trị, confidence và lỗi validation.
- [ ] Quyền reviewer, approver, master data owner, kế toán và IT tuân thủ SoD.
- [ ] AI không tự thực hiện posting, thanh toán hoặc thay đổi master vượt phạm vi được phê duyệt.
- [ ] Audit trail lưu model/version, rule, threshold, kết quả, chỉnh sửa và người duyệt.
- [ ] Dữ liệu tài liệu được bảo vệ theo quyền, retention và chính sách nhà cung cấp.
- [ ] Có KPI vận hành, cảnh báo drift, owner và phương án quay về review thủ công.
- [ ] SIT/UAT bao phủ duplicate, mismatch, hard gate, retry, lỗi scan, quyền và downstream posting.

## Kết luận

AI hỗ trợ chứng từ chỉ nên được đưa vào ERP khi chất lượng đã được đo trên **bộ mẫu có nhãn đúng, đại diện và độc lập**, với metric phù hợp cho từng trường và quyết định. Ngưỡng confidence phải được hiệu chỉnh theo dữ liệu, hậu quả của lỗi và năng lực review; các hard gate về master, đối chiếu, thuế, quyền và thanh toán vẫn phải được thực thi. Khi AI tạo kết quả có bằng chứng, quy tắc ERP kiểm tra chéo, con người xử lý ngoại lệ và audit trail giữ được toàn bộ lịch sử, doanh nghiệp có thể tự động hóa từng phần mà vẫn bảo vệ tính đúng đắn của chứng từ và sổ kế toán.
