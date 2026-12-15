# Thử nghiệm khảo sát kỹ thuật (spike) khi chưa hiểu công nghệ hoặc giải pháp

Khi phát triển một chức năng mới, đôi khi nhóm chưa biết một thư viện có đáp ứng yêu cầu hay không, một API bên ngoài có hỗ trợ luồng dữ liệu cần thiết hay không, hoặc một cách thiết kế có hoạt động với giới hạn hiệu năng và vận hành của hệ thống hay không. Nếu bắt đầu triển khai đầy đủ khi những câu hỏi này còn bỏ ngỏ, nhóm có thể đầu tư nhiều ngày vào một hướng đi không phù hợp.

**Spike** là một hoạt động khảo sát có phạm vi và thời hạn giới hạn, nhằm giảm một bất định kỹ thuật cụ thể trước khi quyết định cách triển khai. Nhóm tạo một thí nghiệm nhỏ, thu thập bằng chứng, ghi lại điều đã học và đưa ra khuyến nghị. Kết quả của spike có thể là chọn một giải pháp, loại bỏ một phương án, xác định rủi ro cần thử tiếp hoặc kết luận rằng chưa đủ bằng chứng để quyết định.

Trong Test-Driven Development (TDD), spike có vai trò hỗ trợ khi nhóm chưa hiểu công nghệ hoặc chưa biết cách diễn đạt yêu cầu thành test. Spike giúp khám phá khả năng của công nghệ và các ràng buộc thực tế. Sau khi hiểu rõ, nhóm quay lại thiết kế hợp đồng, viết test thể hiện hành vi cần có rồi triển khai bằng các vòng Red–Green–Refactor nhỏ. Mã thử nghiệm của spike không tự động trở thành mã production.

## 1. Spike giải quyết loại bất định nào?

Một spike nên bắt đầu từ một câu hỏi chưa có câu trả lời đáng tin cậy và câu trả lời đó có thể làm thay đổi quyết định kỹ thuật.

Ví dụ:

- Thư viện đọc CSV có xử lý đúng dấu nháy, ký tự UTF-8 và dòng nhiều dòng hay không?
- Provider có hỗ trợ idempotency key cho yêu cầu thanh toán hay không?
- Database hiện tại có đáp ứng truy vấn tìm kiếm theo bộ lọc và thứ tự yêu cầu không?
- Một ứng dụng có thể phát event theo schema mới mà vẫn tương thích với consumer cũ không?
- Cách mã hóa dữ liệu có đạt yêu cầu độ trễ và kích thước payload không?
- Một framework có thể tích hợp với cơ chế xác thực hoặc logging đang dùng không?
- Một kiến trúc có cho phép xử lý dữ liệu theo luồng mà không giữ toàn bộ dữ liệu trong bộ nhớ không?

Không phải mọi điều chưa biết đều cần spike. Nếu câu hỏi có thể trả lời bằng cách đọc tài liệu chính thức, xem ví dụ đã được kiểm chứng hoặc hỏi nhóm sở hữu công nghệ, hãy dùng cách ít tốn công hơn trước. Spike phù hợp khi tài liệu chưa đủ, môi trường thực tế có thể khác tài liệu hoặc cần đo/quan sát hành vi để ra quyết định.

## 2. Phân biệt spike với prototype, proof of concept và production code

Các hoạt động này có thể dùng chung một số kỹ thuật, nhưng mục tiêu và tiêu chí kết thúc khác nhau.

| Hoạt động | Mục tiêu chính | Đầu ra thường có | Có được dùng production ngay không? |
|---|---|---|---|
| Spike | Giảm một bất định cụ thể để hỗ trợ quyết định. | Bằng chứng, ghi chú, khuyến nghị hoặc câu hỏi còn mở. | Không mặc định. |
| Proof of Concept (PoC) | Chứng minh một ý tưởng có thể thực hiện được trong phạm vi nhỏ. | Một luồng tối thiểu cho thấy khả năng khả thi. | Chỉ khi được thiết kế, kiểm tra và hoàn thiện lại theo tiêu chuẩn production. |
| Prototype | Khám phá trải nghiệm, luồng sử dụng hoặc cấu trúc giải pháp. | Mô hình tương tác hoặc bản thử nghiệm để nhận phản hồi. | Thường không; cần đánh giá và triển khai lại. |
| Sản phẩm triển khai | Cung cấp hành vi ổn định, bảo mật và có thể vận hành. | Mã nguồn, test, cấu hình, tài liệu vận hành và giám sát. | Có, sau quy trình review và phát hành. |

Một spike có thể tạo ra một PoC nhỏ, nhưng không phải mọi spike đều cần viết code. Có thể khảo sát bằng tài liệu, truy vấn mẫu, đo đạc, thử cấu hình hoặc một cuộc kiểm tra với nhà cung cấp. Hãy chọn phương pháp nhỏ nhất đủ trả lời câu hỏi.

## 3. Viết câu hỏi spike có thể trả lời

Một câu hỏi quá rộng như “Nên dùng công nghệ nào?” không cho biết cần kiểm tra điều gì và khi nào có thể dừng. Hãy giới hạn câu hỏi theo một năng lực hoặc rủi ro.

Ví dụ câu hỏi chưa tốt:

- “Tìm hiểu Kafka.”
- “Thử xem database mới có tốt không.”
- “Nghiên cứu cách tăng hiệu năng.”
- “Xem có nên chuyển sang microservices không.”

Ví dụ câu hỏi tốt hơn:

- “Consumer hiện tại có thể xử lý message phiên bản 2 mà không làm hỏng message phiên bản 1 không?”
- “Thư viện CSV A có đọc đúng trường chứa dấu phẩy, dấu nháy kép và newline trong UTF-8 không?”
- “Truy vấn lọc theo tenant, trạng thái và khoảng ngày có đáp ứng mục tiêu thời gian trên bộ dữ liệu đại diện không?”
- “Provider thanh toán có trả lại cùng transaction khi nhận lại cùng idempotency key sau timeout không?”

Một câu hỏi tốt thường có bốn phần:

1. **Bối cảnh:** chức năng hoặc ranh giới nào đang được xây dựng?
2. **Bất định:** điều gì nhóm chưa biết hoặc chưa kiểm chứng?
3. **Điều kiện:** môi trường, dữ liệu và giới hạn nào cần áp dụng?
4. **Quyết định bị ảnh hưởng:** câu trả lời sẽ giúp chọn, loại bỏ hay điều chỉnh phương án nào?

## 4. Đặt giả thuyết và tiêu chí thành công trước khi thử

Nếu chỉ chạy thử rồi xem kết quả, nhóm dễ chọn lọc bằng chứng theo phương án mình đã thích. Hãy ghi trước giả thuyết và điều kiện chấp nhận.

Ví dụ khảo sát thư viện nhập CSV:

**Câu hỏi:** Thư viện có xử lý được file nhập của khách hàng với dữ liệu lớn và định dạng thực tế không?

**Giả thuyết:** Thư viện có thể đọc theo luồng, giữ đúng nội dung trường UTF-8 và phát hiện dòng lỗi mà không phải tải toàn bộ file vào bộ nhớ.

**Tiêu chí đánh giá:**

- Đọc đúng trường có dấu phẩy nằm trong dấu nháy.
- Đọc đúng dấu nháy kép được escape.
- Xử lý newline nằm trong trường được trích dẫn.
- Giữ đúng ký tự tiếng Việt.
- Có thể đọc từng bản ghi mà không giữ toàn bộ file trong bộ nhớ.
- Báo lỗi có vị trí hoặc thông tin đủ để xác định dòng sai.
- Hiệu năng và mức sử dụng bộ nhớ nằm trong ngưỡng đã thống nhất trên dữ liệu đại diện.

Tiêu chí cần đo được hoặc quan sát được. Tránh tiêu chí mơ hồ như “nhanh”, “dễ dùng” hoặc “ổn định” nếu chưa xác định cách đánh giá.

## 5. Timebox để spike không biến thành dự án thứ hai

Spike cần thời hạn kết thúc rõ. Timebox là giới hạn thời gian dành cho việc tìm câu trả lời, không phải cam kết rằng mọi bất định đều sẽ được giải quyết.

Một số cách tổ chức:

- Câu hỏi hẹp, có thể kiểm tra bằng một ví dụ: vài giờ.
- Tích hợp thư viện hoặc API cần môi trường thử: khoảng một ngày.
- Đánh giá nhiều phương án có benchmark và phối hợp với provider: có thể cần vài ngày, nhưng nên chia thành các câu hỏi nhỏ và mốc review.

Đây là gợi ý tổ chức, không phải quy tắc cứng. Thời lượng thực tế phụ thuộc mức độ rủi ro và khả năng truy cập môi trường. Nếu timebox kết thúc mà chưa đủ bằng chứng, hãy báo rõ phần chưa biết và đề xuất quyết định tiếp theo. Không âm thầm kéo dài spike chỉ vì đã đầu tư công sức.

Trước khi bắt đầu, xác định:

- Người chịu trách nhiệm và người cần tham gia.
- Thời điểm bắt đầu và kết thúc.
- Câu hỏi duy nhất hoặc nhóm câu hỏi có liên quan chặt chẽ.
- Tài nguyên được phép sử dụng.
- Đầu ra bắt buộc.
- Điều kiện dừng sớm nếu phương án thất bại rõ ràng.

## 6. Chọn thí nghiệm nhỏ nhất có thể phân biệt các phương án

Không cần xây toàn bộ ứng dụng để thử một thư viện. Hãy tạo một lát mỏng tập trung vào điểm bất định.

Ví dụ khi khảo sát một API bên ngoài, thí nghiệm có thể chỉ cần:

1. Gửi một request mẫu đúng schema.
2. Nhận response thành công.
3. Thử một response lỗi quan trọng.
4. Kiểm tra timeout hoặc retry nếu đó là rủi ro cần đánh giá.
5. Ghi lại request/response đã ẩn dữ liệu nhạy cảm.

Nếu câu hỏi là khả năng mở rộng, thí nghiệm cần dữ liệu và tải gần với trường hợp thực tế hơn. Một request duy nhất không thể chứng minh khả năng chịu tải. Nếu câu hỏi là tính tương thích, cần chạy cả consumer/provider hoặc ít nhất xác minh schema thực tế.

Hãy tránh thử quá nhiều biến cùng lúc. Nếu thay thư viện, cấu hình, database và dataset trong một lượt, khi kết quả thay đổi sẽ khó biết nguyên nhân. Giữ các điều kiện khác ổn định để phép thử có giá trị giải thích.

## 7. Thiết kế thí nghiệm có thể lặp lại

Một spike tốt có thể được người khác chạy lại hoặc kiểm chứng. Ghi rõ:

- Phiên bản runtime, framework, thư viện và hệ điều hành liên quan.
- Cấu hình đã dùng, ngoại trừ secret.
- Kích thước, cấu trúc và nguồn dữ liệu thử.
- Các bước chạy và lệnh cần thiết.
- Số lần đo và cách tính kết quả.
- Những yếu tố có thể làm kết quả thay đổi.
- Các giả định và giới hạn của môi trường thử.

Với benchmark, một lần chạy thường không đủ. Nên có bước warm-up khi runtime/JIT cần thiết, chạy nhiều lượt, ghi median và các percentile phù hợp, đồng thời quan sát CPU, memory, I/O và GC nếu liên quan. Không so sánh hai phương án trên môi trường khác nhau rồi kết luận khác biệt đến từ công nghệ.

Nếu không thể tái tạo môi trường production, hãy nói rõ điều đó. Một spike trên laptop có thể phát hiện vấn đề định dạng hoặc API, nhưng không đủ để khẳng định hiệu năng trong cụm production.

## 8. Ví dụ khảo sát thư viện nhập CSV

Giả sử ứng dụng cần nhập dữ liệu giao dịch từ file CSV của nhiều đối tác. Nhóm chưa rõ thư viện nào xử lý đúng định dạng và mức dữ liệu dự kiến.

### Phạm vi spike

- So sánh tối đa hai thư viện đang được cân nhắc.
- Chỉ kiểm tra parsing, streaming, lỗi định dạng và khả năng đóng tài nguyên.
- Dùng một bộ fixture tổng hợp có các trường hợp thực tế.
- Không xây UI, lưu database hoặc quy trình import đầy đủ.
- Kết thúc sau một ngày làm việc hoặc khi đã có đủ bằng chứng cho quyết định ban đầu.

### Dataset thử

| Trường hợp | Dữ liệu mẫu | Điều cần quan sát |
|---|---|---|
| Dòng đơn giản | `A-01,100.00` | Đọc đúng hai trường. |
| Dấu phẩy trong trường | `"Nguyen, An",100.00` | Không tách nhầm thành ba trường. |
| Dấu nháy được escape | `"He said ""yes""",100.00` | Giữ đúng nội dung dấu nháy. |
| Newline trong trường | Trường ghi chú có nhiều dòng | Không coi newline trong quote là kết thúc bản ghi. |
| UTF-8 | Tên có dấu tiếng Việt | Không lỗi encoding hoặc mất ký tự. |
| Dòng thiếu trường | Chỉ có một cột | Có chính sách báo lỗi hoặc xử lý rõ ràng. |
| File lớn | Dữ liệu tổng hợp theo quy mô dự kiến | Có thể đọc theo luồng và sử dụng bộ nhớ phù hợp. |

### Cách thực hiện

1. Tạo fixture nhỏ và fixture lớn có thể sinh lại từ cùng một seed.
2. Viết một chương trình thử độc lập cho mỗi thư viện.
3. Đưa cùng dữ liệu và cùng cấu hình encoding vào mỗi phương án.
4. So sánh kết quả parse với expected đã xác định trước.
5. Đo thời gian, mức bộ nhớ và hành vi khi gặp dòng lỗi.
6. Ghi lại phiên bản thư viện và các thiết lập cần thiết.
7. Kết luận thư viện nào đáp ứng tiêu chí hoặc điều gì cần kiểm tra thêm.

Spike này không cần tạo `CsvImportService` hoàn chỉnh, mapping sang domain, repository hoặc endpoint. Sau khi chọn thư viện, nhóm sẽ thiết kế API miền và viết test TDD cho import service ở công việc triển khai chính thức.

## 9. Ví dụ khảo sát tích hợp API có idempotency

Giả sử use case cần gọi provider để tạo một giao dịch nhưng tài liệu chưa rõ provider có bảo đảm cùng idempotency key trả lại cùng giao dịch hay không.

Spike có thể kiểm tra:

1. Gửi request tạo giao dịch với key `spike-payment-001` và payload cố định.
2. Ghi nhận transaction ID và response.
3. Gửi lại cùng key, cùng payload.
4. Xác nhận provider trả lại kết quả cũ hoặc mô tả chính xác hành vi được công bố.
5. Gửi cùng key nhưng payload khác để kiểm tra cách provider xử lý xung đột.
6. Tạo một key mới để xác nhận đó là ý định mới.
7. Nếu có thể, mô phỏng timeout sau khi provider đã nhận request và thử lại cùng key.

Điều kiện an toàn:

- Chỉ dùng sandbox hoặc môi trường thử được provider cho phép.
- Không dùng thẻ, tài khoản hoặc dữ liệu khách hàng thật.
- Không gửi request tạo giao dịch tới production chỉ để khảo sát.
- Không log secret, token hoặc thông tin thanh toán.
- Ghi rõ thời hạn lưu key và phạm vi bảo đảm của provider.

Kết quả spike giúp quyết định cách xây payment adapter. Nó chưa thay thế contract test, integration test hoặc quy trình đối soát của hệ thống thật.

## 10. Dùng ma trận tiêu chí để so sánh giải pháp

Khi có nhiều phương án, hãy xác định tiêu chí và trọng số trước khi xem kết quả để tránh chọn theo cảm tính.

Ví dụ đánh giá thư viện nhập CSV:

| Tiêu chí | Trọng số minh họa | Phương án A | Phương án B | Bằng chứng |
|---|---:|---|---|---|
| Đúng định dạng thực tế | 30% | Đạt | Đạt một phần | Bộ fixture quote/newline/UTF-8. |
| Streaming | 20% | Đạt | Đạt | Quan sát cách đọc và mức bộ nhớ. |
| Xử lý lỗi | 15% | Đạt | Đạt | Dòng lỗi và thông báo. |
| Hiệu năng | 15% | Tốt | Trung bình | Benchmark cùng dataset. |
| Tích hợp và bảo trì | 10% | Dễ tích hợp | Cần adapter bổ sung | Thử với runtime hiện tại. |
| Giấy phép và hỗ trợ | 10% | Phù hợp | Cần xác minh | Tài liệu và thông tin phát hành. |

Trọng số trong bảng chỉ minh họa. Nhóm cần chọn trọng số dựa trên rủi ro và yêu cầu sản phẩm. Một tiêu chí bắt buộc không nên bị bù bởi điểm cao ở tiêu chí khác. Ví dụ, nếu thư viện không xử lý đúng dữ liệu hợp lệ của khách hàng, hiệu năng cao không làm nó trở thành lựa chọn phù hợp.

## 11. Ghi nhận bằng chứng, không chỉ ghi ý kiến

Kết luận như “thư viện A có vẻ nhanh hơn” không đủ để nhóm khác đánh giá. Hãy lưu số liệu và cách đo:

- Dataset có bao nhiêu bản ghi và kích thước file bao nhiêu?
- Mỗi phương án chạy trên phiên bản runtime nào?
- Có warm-up không và chạy bao nhiêu lượt?
- Đo thời gian toàn bộ hay thời gian parse thuần?
- Có tính thời gian I/O, kết nối mạng hoặc khởi tạo không?
- Đo memory theo cách nào và có bao gồm heap/GC không?
- Kết quả nào là trung vị, percentile hoặc giá trị cực đại?
- Có lỗi hoặc lần chạy bất thường nào bị loại bỏ không, và vì sao?

Không loại bỏ một kết quả bất thường chỉ vì nó làm phương án ưa thích trông kém hơn. Nếu có outlier, hãy tìm nguyên nhân và báo cáo cả số liệu gốc cùng cách xử lý.

Với spike về khả năng tương thích, bằng chứng có thể là request/response đã ẩn thông tin nhạy cảm, schema validation, log phiên bản, hoặc test nhỏ tái hiện được. Với spike kiến trúc, bằng chứng có thể là sơ đồ luồng, thử nghiệm transaction, hoặc một kịch bản lỗi đã quan sát.

## 12. Xác định rủi ro và giới hạn của kết quả

Mọi spike đều có giới hạn. Một thử nghiệm nhỏ có thể chứng minh một trường hợp khả thi, nhưng không chứng minh toàn bộ hệ thống sẵn sàng production.

Hãy phân biệt:

- **Đã xác minh:** điều kiện được thử trực tiếp và có bằng chứng.
- **Có dấu hiệu khả thi:** thử nghiệm thành công nhưng phạm vi còn hẹp.
- **Chưa kiểm chứng:** chưa có phép thử hoặc dữ liệu đủ đại diện.
- **Không đạt:** điều kiện bắt buộc không được đáp ứng trong phạm vi đã thử.
- **Không kết luận được:** môi trường, dữ liệu hoặc công cụ không cho phép xác định.

Ví dụ, spike gọi API thành công một lần chỉ xác minh luồng cơ bản. Nó chưa chứng minh provider đáp ứng tải cao, xử lý lỗi mạng, bảo vệ dữ liệu, hỗ trợ SLA hoặc tương thích lâu dài. Đừng chuyển “đã gọi thành công” thành “đủ điều kiện triển khai”.

## 13. Phân biệt kết quả âm tính với thí nghiệm thất bại

Một spike có thể kết luận rằng phương án không phù hợp. Đó vẫn là kết quả có giá trị nếu câu hỏi và phép thử được thiết kế đúng.

Ví dụ:

- Thư viện không hỗ trợ định dạng bắt buộc: loại phương án.
- Provider không có cơ chế idempotency cho thao tác ghi: ghi nhận rủi ro và xem xét giải pháp bảo vệ ở phía mình hoặc chọn provider khác.
- Truy vấn không đáp ứng ngưỡng trong dữ liệu đại diện: cần thay index, mô hình dữ liệu hoặc phương án lưu trữ.
- API không cho phép lấy dữ liệu cần thiết: cần thay đổi yêu cầu hoặc thiết kế tích hợp.

Ngược lại, thí nghiệm có thể thất bại do môi trường sai, credential không hợp lệ, dữ liệu không đại diện hoặc cách đo lỗi. Khi đó, không nên kết luận công nghệ không đáp ứng. Hãy phân loại nguyên nhân và quyết định có cần một spike tiếp theo hay không.

## 14. Quyết định khi spike chưa đủ bằng chứng

Không phải lúc nào timebox cũng kết thúc bằng lựa chọn A hoặc B. Có thể cần thêm thông tin từ provider, một dataset thực tế hơn hoặc một thử nghiệm khác.

Khi chưa đủ bằng chứng, hãy ghi:

- Câu hỏi nào đã được trả lời?
- Câu hỏi nào còn mở?
- Bằng chứng nào đang thiếu?
- Rủi ro của việc quyết định ngay là gì?
- Cần ai hoặc môi trường nào để kiểm tra tiếp?
- Thời gian và chi phí ước tính cho bước tiếp theo?
- Có phương án an toàn tạm thời nào không?

Nếu rủi ro còn lại lớn hơn mức nhóm chấp nhận, không nên ép một kết luận chỉ để đóng spike. Có thể đề xuất một spike hẹp tiếp theo với câu hỏi và timebox mới, hoặc chọn giải pháp bảo thủ hơn.

## 15. Tổ chức mã spike để không bị nhầm với mã production

Nếu spike cần code, hãy cô lập nó:

- Dùng branch, thư mục sandbox hoặc module thử riêng.
- Đặt tên và README ghi rõ đây là spike, câu hỏi đang khảo sát và ngày/timebox.
- Không đưa secret hoặc dữ liệu production vào repository.
- Không cấu hình tự động deploy hoặc kết nối production.
- Không thêm dependency thử nghiệm vào module production nếu chưa có quyết định.
- Không để code spike trở thành một phần của build/release mặc định ngoài ý muốn.
- Khi kết thúc, xóa hoặc lưu trữ theo quy ước; giữ lại kết quả và bằng chứng cần thiết.

Không nhất thiết phải xóa mọi đoạn code spike ngay lập tức. Có thể giữ một repository thử nghiệm nếu nó giúp tái hiện benchmark hoặc kiểm chứng một hành vi khó. Nhưng phải đánh dấu rõ, tránh import vào production và quản lý dependency/rủi ro bảo mật như một artifact thử nghiệm.

## 16. Không đưa code spike thẳng vào production

Code spike thường được viết để học nhanh, không phải để bảo trì lâu dài. Nó có thể bỏ qua:

- Xác thực đầu vào và phân quyền.
- Xử lý lỗi đầy đủ và timeout.
- Retry, idempotency và transaction.
- Logging, metric, tracing và cảnh báo.
- Giới hạn tài nguyên và bảo vệ dữ liệu.
- Cấu hình theo môi trường.
- Test hồi quy, contract test và kiểm tra bảo mật.
- Khả năng đọc, đặt tên và phân chia trách nhiệm.

Khi quyết định dùng công nghệ đã khảo sát, hãy triển khai lại qua quy trình phát triển bình thường. Có thể tái sử dụng kiến thức, fixture, dữ liệu đo hoặc một đoạn mã nhỏ sau khi review, nhưng phải đánh giá lại chất lượng và kiểm tra bằng test phù hợp. Không coi việc spike chạy được là bằng chứng mã đó sẵn sàng phát hành.

## 17. Chuyển kết quả spike thành công việc TDD

Sau spike, nhóm cần chuyển điều đã học thành hợp đồng và test có thể duy trì.

Ví dụ từ spike khảo sát CSV:

1. Ghi lại thư viện đã chọn và các giới hạn định dạng.
2. Xác định API miền như `CsvTransactionImporter` thay vì để domain phụ thuộc trực tiếp vào lớp parser.
3. Viết test cho các hành vi được yêu cầu: quote, UTF-8, dòng lỗi, dữ liệu trống và giới hạn kích thước.
4. Chạy test để thấy lỗi ban đầu (Red).
5. Viết adapter tối thiểu dùng thư viện đã chọn (Green).
6. Refactor mapping, validation và xử lý lỗi.
7. Bổ sung integration test cho file lớn, resource cleanup và hiệu năng khi cần.
8. Duy trì các test ở pipeline như một phần của hợp đồng sản phẩm.

Spike trả lời “công nghệ có thể làm được điều này trong điều kiện nào?”. TDD của sản phẩm trả lời “ứng dụng phải hành xử thế nào và làm sao bảo vệ hành vi đó qua thay đổi?”. Hai hoạt động liên tiếp nhưng có mục tiêu khác nhau.

## 18. Ví dụ chuyển từ spike sang test có thể duy trì

Giả sử spike cho thấy parser có thể đọc theo luồng. Khi triển khai sản phẩm, nhóm không nên chỉ giữ test gọi trực tiếp parser. Hãy xác định hợp đồng của importer:

```java
interface TransactionImporter {
    ImportResult importFrom(Path source);
}

record ImportResult(int importedCount, List<ImportIssue> issues) {}

record ImportIssue(int rowNumber, String code, String message) {}
```

Test ở mức miền có thể xác nhận dữ liệu hợp lệ được nhập và lỗi được báo theo hợp đồng. Test adapter kiểm tra parser thực tế xử lý đúng fixture CSV. Test tích hợp kiểm tra đường dẫn, quyền đọc, encoding và đóng stream.

Ví dụ test hành vi:

```java
@Test
void reportsInvalidRowWithoutLosingValidRows() {
    Path source = fixtureWithOneInvalidRow();

    ImportResult result = importer.importFrom(source);

    assertEquals(2, result.importedCount());
    assertEquals(1, result.issues().size());
    assertEquals(3, result.issues().getFirst().rowNumber());
}
```

Đây là hợp đồng minh họa; quyết định tiếp tục nhập các dòng hợp lệ khi có dòng sai phải được xác nhận với nghiệp vụ. Nếu chính sách yêu cầu từ chối toàn bộ file khi có lỗi, expected cần phản ánh điều đó. Spike giúp hiểu parser có khả năng cung cấp thông tin gì; yêu cầu sản phẩm quyết định ứng dụng xử lý ra sao.

## 19. Ghi lại quyết định kỹ thuật

Kết quả spike nên kết thúc bằng một quyết định dễ tìm lại. Có thể dùng một bản ghi quyết định kiến trúc (ADR) ngắn hoặc một mục trong tài liệu kỹ thuật của dự án.

Một bản ghi tối thiểu gồm:

| Mục | Nội dung cần ghi |
|---|---|
| Bối cảnh | Vấn đề và lý do cần khảo sát. |
| Câu hỏi | Bất định cần giảm. |
| Phương án | Những lựa chọn đã xem xét. |
| Phương pháp | Dataset, môi trường, cách thử và cách đo. |
| Kết quả | Bằng chứng, số liệu và trường hợp không đạt. |
| Quyết định | Chọn, loại bỏ, hoãn hoặc cần khảo sát thêm. |
| Lý do | Vì sao quyết định phù hợp với yêu cầu. |
| Rủi ro còn lại | Điều chưa được kiểm chứng và cách theo dõi. |
| Hành động tiếp theo | Test, implementation task, contract test hoặc spike tiếp theo. |
| Người và ngày | Người thực hiện, reviewer và thời điểm quyết định. |

Không chỉ ghi “chọn thư viện A vì tốt hơn”. Hãy ghi tiêu chí nào A đáp ứng, B không đáp ứng, bằng chứng nào hỗ trợ và giới hạn của phép thử. Điều này giúp nhóm sau hiểu quyết định và tránh lặp lại cùng một khảo sát.

## 20. Chia sẻ kết quả và review spike

Spike không nên là kiến thức chỉ nằm trong máy của một người. Trước khi kết thúc, hãy chia sẻ:

- Câu hỏi và timebox đã thống nhất.
- Những gì đã thử và những gì không thử.
- Bằng chứng có thể tái hiện.
- Kết quả so với tiêu chí.
- Rủi ro và giới hạn.
- Khuyến nghị và quyết định cần người có thẩm quyền xác nhận.

Review spike tập trung vào chất lượng bằng chứng và tính hợp lý của quyết định, không yêu cầu code thử nghiệm phải có cấu trúc như production. Tuy vậy, người review cần có thể hiểu cách chạy và kiểm tra kết quả. Nếu spike liên quan tới bảo mật, dữ liệu nhạy cảm hoặc dịch vụ trả phí, cần có người chịu trách nhiệm xác nhận phạm vi và quyền sử dụng môi trường.

## 21. Những dấu hiệu spike đang đi sai hướng

- **Câu hỏi quá rộng:** không biết cần trả lời điều gì để kết thúc.
- **Không có timebox:** thử nghiệm tiếp tục mở rộng mà không có quyết định.
- **Xây cả sản phẩm:** code spike dần trở thành implementation chưa qua kiểm tra.
- **Thử nhiều biến cùng lúc:** kết quả không cho biết yếu tố nào tạo ra khác biệt.
- **Không có tiêu chí thành công:** chọn phương án theo cảm giác.
- **Dữ liệu không đại diện:** kết quả tốt trên ví dụ nhỏ nhưng thất bại với dữ liệu thực tế.
- **Chỉ thử đường thành công:** không xem xét timeout, lỗi, dữ liệu sai hoặc phục hồi.
- **Benchmark thiếu kiểm soát:** so sánh khác môi trường, không ghi phiên bản hoặc chỉ chạy một lần.
- **Bỏ qua rủi ro vận hành:** không xem xét logging, bảo mật, hỗ trợ, giấy phép hoặc nâng cấp.
- **Không ghi kết quả:** người khác phải làm lại từ đầu hoặc hiểu sai quyết định.
- **Đưa code thử vào production:** mang theo shortcut, secret hoặc cấu hình không an toàn.
- **Không quay lại TDD:** kiến thức khảo sát không được chuyển thành test bảo vệ hành vi sản phẩm.

## 22. Quy trình thực hiện một spike

Một quy trình ngắn gọn có thể gồm:

1. **Nêu bất định:** chỉ ra điều chưa biết và quyết định bị ảnh hưởng.
2. **Tìm câu trả lời sẵn có:** đọc tài liệu chính thức, schema, issue đã biết hoặc hỏi người sở hữu công nghệ.
3. **Viết câu hỏi có thể kiểm chứng:** giới hạn phạm vi và điều kiện.
4. **Đặt giả thuyết và tiêu chí:** xác định điều kiện đạt, không đạt và dữ liệu thử.
5. **Timebox:** xác định người thực hiện, thời hạn và điều kiện dừng.
6. **Tạo môi trường cô lập:** dùng sandbox, dữ liệu giả và cấu hình không kết nối production.
7. **Chạy thí nghiệm nhỏ:** thay đổi từng yếu tố và lưu bằng chứng.
8. **Đánh giá giới hạn:** phân biệt điều đã xác minh với điều chưa biết.
9. **Review kết quả:** kiểm tra bằng chứng và khuyến nghị với người liên quan.
10. **Ghi quyết định:** chọn, loại, hoãn hoặc đề xuất spike tiếp theo.
11. **Dọn dẹp:** xóa tài nguyên thử không còn cần thiết và bảo vệ artifact được giữ lại.
12. **Quay lại phát triển sản phẩm:** chuyển yêu cầu thành test và triển khai qua TDD.

```mermaid
flowchart TD
    A[Nhận diện bất định kỹ thuật] --> B[Kiểm tra tài liệu và kiến thức sẵn có]
    B --> C{Đã đủ bằng chứng?}
    C -->|Có| D[Ghi quyết định]
    C -->|Chưa| E[Đặt câu hỏi, giả thuyết và tiêu chí]
    E --> F[Timebox và cô lập môi trường]
    F --> G[Thực hiện thí nghiệm nhỏ]
    G --> H[Thu thập và review bằng chứng]
    H --> I{Đủ cơ sở quyết định?}
    I -->|Chưa| J[Ghi phần chưa biết và hành động tiếp]
    I -->|Có| D
    D --> K[Thiết kế hợp đồng và test TDD]
    K --> L[Triển khai production có kiểm soát]
```

## 23. Checklist trước, trong và sau spike

**Trước khi bắt đầu**

- [ ] Câu hỏi có gắn với một quyết định kỹ thuật cụ thể không?
- [ ] Đã kiểm tra tài liệu hoặc bằng chứng sẵn có chưa?
- [ ] Phạm vi và tiêu chí thành công có thể quan sát/đo lường không?
- [ ] Có dữ liệu đại diện và môi trường phù hợp không?
- [ ] Timebox, người chịu trách nhiệm và điều kiện dừng đã rõ chưa?
- [ ] Có giới hạn an toàn về dữ liệu, credential, chi phí và production không?

**Trong khi thực hiện**

- [ ] Thí nghiệm chỉ kiểm tra câu hỏi đã chọn không?
- [ ] Các điều kiện được giữ ổn định để so sánh công bằng không?
- [ ] Kết quả và phiên bản công cụ có được ghi lại không?
- [ ] Có kiểm tra lỗi và giới hạn quan trọng thay vì chỉ happy path không?
- [ ] Có tránh mở rộng scope ngoài timebox không?

**Khi kết thúc**

- [ ] Kết luận phân biệt rõ điều đã xác minh và điều chưa biết không?
- [ ] Có bằng chứng đủ để người khác review hoặc chạy lại không?
- [ ] Quyết định và lý do đã được ghi lại chưa?
- [ ] Rủi ro còn lại và hành động tiếp theo đã rõ chưa?
- [ ] Code spike được cô lập, dọn dẹp hoặc đánh dấu rõ chưa?
- [ ] Kết quả đã được chuyển thành hợp đồng và test TDD phù hợp chưa?

Spike giúp nhóm giảm bất định trước khi đầu tư vào một giải pháp lớn. Một spike hiệu quả có câu hỏi hẹp, tiêu chí rõ, timebox hữu hạn, môi trường an toàn và bằng chứng có thể review. Kết quả có thể là chọn một hướng, loại một phương án hoặc xác định điều cần khảo sát tiếp. Khi kiến thức thu được được chuyển thành quyết định, hợp đồng và test TDD, nhóm vừa tránh triển khai dựa trên giả định vừa giữ được chất lượng lâu dài của mã production.
