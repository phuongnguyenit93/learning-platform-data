# Tránh sửa cấu hình để che sai dữ liệu hoặc sai cách thực hiện nghiệp vụ

## Mục tiêu bài học

Trong phạm vi SAP Functional, cấu hình cần phản ánh quy tắc nghiệp vụ đã thống nhất và tạo ra kết quả có thể kiểm chứng giữa tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Khi giao dịch bị chặn hoặc kết quả khác dự kiến, người phụ trách phân hệ cần xác định nguyên nhân trước khi thay đổi quy tắc.

Sau bài học này, bạn có thể:

- Phân biệt sai dữ liệu, sai thao tác, sai quy trình và sai cấu hình dựa trên bằng chứng.
- Giải thích vì sao việc hết thông báo lỗi chưa chứng minh một giao dịch đã đúng.
- Chọn cách khắc phục phù hợp với nơi phát sinh sai lệch và trạng thái chứng từ.
- Xác định khi nào thực sự cần đổi cấu hình, phạm vi cần kiểm thử và điều kiện đóng vấn đề.
- Đối chiếu dữ liệu chủ, chứng từ nguồn, chứng từ tiếp theo và kết quả kế toán để phát hiện một cách sửa đang che nguyên nhân.

Các tình huống dưới đây là ví dụ học tập độc lập. Mã vật tư, số tiền và ngày tháng được đặt riêng cho từng ca; không cộng dồn giữa các ca. Các kết quả là kỳ vọng dùng để thiết kế kiểm thử, không phải báo cáo đã chạy trên một hệ thống SAP thực tế.

## 1. Phân biệt quy tắc đúng với dữ liệu đang vi phạm quy tắc

Một thông báo chặn có thể là bằng chứng hệ thống đang thực hiện đúng nhiệm vụ. Chẳng hạn, quy trình yêu cầu hóa đơn phải được đối chiếu với lượng hàng đã nhận. Khi lượng hóa đơn lớn hơn lượng có căn cứ nhận hàng, việc cần làm đầu tiên là xác minh lượng và chứng từ tham chiếu. Nới kiểm soát ngay có thể cho phép xử lý tiếp nhưng để lại sai lệch trong công nợ hoặc đối chiếu mua hàng.

Ngược lại, cấu hình cũng có thể sai. Một quy trình đã được phê duyệt có thể cần một tổ hợp tổ chức hoặc một cách xử lý mà hệ thống chưa thiết lập đúng. Không sửa cấu hình trong tình huống này cũng không giải quyết được vấn đề. Điều cần tránh là dùng thay đổi quy tắc để khiến một bộ dữ liệu sai trông như hợp lệ.

Có thể dùng ba câu hỏi theo thứ tự:

1. **Nghiệp vụ đúng phải tạo ra kết quả nào?** Nêu rõ lượng, giá trị, đơn vị, tổ chức, kỳ, tài khoản hoặc đối tượng chịu chi phí cần có.
2. **Dữ liệu và thao tác hiện tại có mô tả đúng nghiệp vụ ấy không?** Đối chiếu với chứng từ và trách nhiệm xử lý thực tế.
3. **Với dữ liệu hợp lệ và thao tác đúng, quy tắc hệ thống có cho ra kết quả cần có không?** Chỉ đến đây mới đủ cơ sở xem xét lỗi cấu hình.

Nếu không xác định được kết quả đúng ở câu hỏi đầu tiên, đổi một giá trị cấu hình chỉ là thử nghiệm thiếu tiêu chí. Một người muốn hóa đơn được thanh toán ngay, trong khi người kiểm soát muốn giữ chặn đến khi có xác nhận nhận hàng, có thể đang bất đồng về chính sách. Đây chưa phải bằng chứng hệ thống sai.

### 1.1. Ba loại “thành công” cần kiểm tra riêng

| Điều quan sát được | Điều có thể kết luận | Điều còn phải kiểm tra |
|---|---|---|
| Người dùng lưu được màn hình | Hệ thống chấp nhận thao tác lưu ở trạng thái đó | Chứng từ đang nháp, lưu tạm hay đã hạch toán; còn bước nào phải hoàn tất |
| Giao dịch không còn thông báo lỗi | Điều kiện gây thông báo không xuất hiện trong lần chạy này | Dữ liệu có bị đổi để né kiểm tra; kiểm soát nào đã bị vô hiệu hóa |
| Có chứng từ kế toán hoặc chứng từ tiếp theo | Đã phát sinh kết quả ở một bước của luồng | Đúng tổ chức, kỳ, tài khoản, lượng, số tiền và trạng thái thanh toán hay chưa |

Với Logistics Invoice Verification, SAP mô tả trường hợp vượt giới hạn dung sai trên vẫn có thể hạch toán hóa đơn và tự động chặn thanh toán. Vì vậy, “đã hạch toán”, “được thanh toán” và “không còn sai lệch” phải được xác minh riêng. Không suy rằng đặt giới hạn trên bằng 0 luôn có nghĩa hóa đơn bị từ chối hạch toán. Cần đọc logic của loại dung sai và trạng thái thực tế. [SAP Learning – Entering Invoices with Variances](https://learning.sap.com/courses/invoice-verification-in-sap-s-4hana/entering-invoices-with-variances-1).

## 2. Tìm đúng lớp nguyên nhân

Một triệu chứng có thể có nhiều nguyên nhân. Ví dụ “không xác định được tài khoản” chỉ mô tả điểm dừng; chưa chứng minh bảng xác định tài khoản đang thiếu. Dữ liệu giao dịch có thể đã dẫn hệ thống đến tổ hợp khác với tổ hợp đúng.

Bảng sau là khung điều tra, không phải quy tắc tự động kết luận từ một thông báo.

| Lớp cần kiểm tra | Dấu hiệu hoặc câu hỏi gợi ý | Hướng xử lý phù hợp khi đã xác nhận |
|---|---|---|
| Thao tác và trình tự | Có chọn sai chứng từ tham chiếu, sai dòng, sai loại nghiệp vụ hoặc bỏ bước không? | Sửa thao tác, hoàn tất bước còn thiếu, cập nhật hướng dẫn thực hiện |
| Dữ liệu giao dịch | Lượng, giá, ngày, đơn vị hoặc đối tượng nhận chi phí có khớp nguồn không? | Sửa dữ liệu trước khi ghi sổ hoặc dùng quy trình điều chỉnh chứng từ tương ứng |
| Dữ liệu chủ | Giá trị có đúng phạm vi tổ chức và thời điểm áp dụng không? Có nhập nhầm phân loại không? | Sửa dữ liệu chủ có kiểm soát; đánh giá riêng chứng từ đã tạo |
| Quy tắc cấu hình | Dữ liệu hợp lệ có bị xử lý trái yêu cầu nghiệp vụ đã thống nhất không? | Đề xuất thay đổi cấu hình trong phạm vi có bằng chứng |
| Quyền truy cập | Người thực hiện có quyền cho hành động và phạm vi tổ chức cần thiết không? | Xác minh với người phụ trách phân quyền, cấp đúng phạm vi được duyệt |
| Mã xử lý hoặc tích hợp | Dữ liệu đầu vào có bị biến đổi, thiếu hoặc nhân đôi qua giao diện không? | Sửa ánh xạ, chương trình hoặc cơ chế xử lý giao diện theo nguyên nhân |
| Thời điểm và trạng thái | Bước trước đã hoàn tất, đồng bộ hoặc được cập nhật chưa? Chứng từ có bị đảo không? | Xử lý trình tự và trạng thái, tránh tạo lại giao dịch khi chưa xác định bản cũ |
| Cách xem kết quả | Báo cáo có dùng cùng ngày, tổ chức, đơn vị và bộ lọc không? | Đồng nhất điều kiện đối chiếu trước khi kết luận dữ liệu sai |

Các lớp này có thể cùng xuất hiện. Một tệp tích hợp dùng sai đơn vị và người dùng lại tham chiếu nhầm đơn mua hàng là hai nguyên nhân cần xử lý riêng. Không nên đóng sự cố chỉ vì đã tìm được một lỗi đầu tiên.

### 2.1. Dấu hiệu của cách sửa đang che nguyên nhân

Cần xem lại đề xuất nếu lý do chủ yếu là “để qua được bước này” và thiếu mô tả kết quả đúng. Một số ví dụ:

- Tăng dung sai để chấp nhận lượng hóa đơn nhập nhầm.
- Mở nhiều kỳ để người dùng không còn gặp lỗi khi chọn sai ngày.
- Cho phép tồn âm để xuất từ sai vị trí lưu kho.
- Đổi quan hệ tổ chức để hợp thức hóa chứng từ lập dưới sai đơn vị.
- Thêm ánh xạ tài khoản cho một phân loại vật tư bị nhập sai.
- Đổi tham số kiểm soát chi phí để làm một báo cáo hết chênh lệch, trong khi lượng hoạt động dùng sai đơn vị.
- Cấp quyền rộng chỉ vì một người không thực hiện được bước thuộc trách nhiệm khác.

Những hành động trên có thể làm luồng chạy tiếp và mở rộng hậu quả sang nhiều giao dịch sau. Rủi ro không chỉ nằm ở chứng từ đang xử lý mà còn ở các trường hợp vốn đang được kiểm soát đúng.

## 3. Thu thập bằng chứng trước khi thử sửa

### 3.1. Lập một mô tả sự cố có thể tái hiện

Một mô tả tốt cần có đủ dữ kiện để người khác kiểm tra cùng hiện tượng:

- Hệ thống, môi trường, phiên bản hoặc edition liên quan; ứng dụng hay giao dịch đang dùng.
- Công ty, nhà máy, vị trí lưu kho hoặc phạm vi tổ chức thực tế của ca.
- Mã chứng từ, dòng chứng từ, mã dữ liệu chủ và thời điểm phát sinh.
- Đầu vào quan trọng: lượng, đơn vị, giá, tiền tệ, ngày, đối tượng phân bổ.
- Thao tác ngay trước khi xảy ra hiện tượng.
- Nguyên văn thông báo và mã thông báo nếu hệ thống hiển thị.
- Trạng thái trước và sau thao tác; số chứng từ phát sinh nếu có.
- Kết quả kỳ vọng cùng căn cứ nghiệp vụ.

Ảnh chụp thông báo hữu ích nhưng thường không đủ. Một ảnh chỉ hiện “không được phép hạch toán” không cho biết ngày nào được nhập, tài khoản nào bị kiểm tra hoặc giao dịch đã ở trạng thái nào.

Không thử lại tùy ý trên môi trường đang vận hành nếu thao tác có thể tạo chứng từ mới. Trước khi chạy lại, xác định lần trước đã tạo được gì để tránh nhân đôi nhận hàng, hóa đơn, xuất hàng hoặc xác nhận sản xuất.

### 3.2. Đối chiếu theo chuỗi phát sinh dữ liệu

Chọn chuỗi phù hợp với nghiệp vụ, rồi kiểm tra tại từng mắt xích:

**Dữ liệu chủ → chứng từ nguồn → chứng từ tiếp theo → bút toán hoặc báo cáo đối chiếu.**

Ví dụ với mua hàng, có thể bắt đầu từ thông tin vật tư và nhà cung cấp liên quan, đi đến đơn mua hàng, nhận hàng và hóa đơn, sau đó kiểm tra kết quả công nợ và đối chiếu nhận hàng/hóa đơn. Với bán hàng, đi từ dữ liệu chủ và đơn bán hàng đến giao hàng, xuất hàng, hóa đơn bán hàng và công nợ khách hàng. Với sản xuất và kiểm soát chi phí, đối chiếu đối tượng sản xuất, lượng xác nhận, tiêu hao và đối tượng nhận chi phí.

Đây là cách tổ chức điều tra. Không giả định mọi luồng đều có đủ các bước hoặc tạo cùng loại bút toán; hãy dùng thiết kế của quy trình đang được triển khai.

Tại mỗi điểm chuyển, ghi:

| Nội dung | Ví dụ câu hỏi |
|---|---|
| Nguồn giá trị | Lượng hoặc đơn vị này được nhập, sao chép, mặc định hay tính từ đâu? |
| Phạm vi | Giá trị thuộc công ty, nhà máy, khách hàng, nhà cung cấp hay thời hạn nào? |
| Thời điểm | Giá trị nào đã có khi chứng từ được tạo? Có thay đổi sau đó không? |
| Kết quả | Dòng tiếp theo nhận lượng, số tiền hoặc đối tượng nào? |
| Điểm sai đầu tiên | Sai lệch xuất hiện từ dữ liệu chủ, chứng từ nguồn hay bước xử lý sau? |

Ưu tiên tìm điểm sai đầu tiên. Một báo cáo cuối luồng có thể phản ánh đúng những chứng từ đã ghi sai trước đó. Thay cách hiển thị báo cáo không sửa được nguồn phát sinh.

### 3.3. Dùng ca đối chứng nhưng giữ điều kiện so sánh

Chọn một trường hợp đúng đã biết trong cùng bối cảnh có thể so sánh. Đặt cạnh trường hợp lỗi và liệt kê khác biệt: tổ chức, vật tư, ngày, đơn vị, loại chứng từ, nguồn tham chiếu, trạng thái nhận hàng hoặc phiên bản dữ liệu.

Không đổi đồng thời nhiều yếu tố rồi kết luận yếu tố cuối cùng là nguyên nhân. Chẳng hạn, nếu vừa đổi nhà máy, vật tư, ngày và loại chứng từ mà giao dịch chạy được, bạn mới biết một tổ hợp khác có thể chạy. Bạn chưa biết thay đổi nào đã giải quyết vấn đề.

Trong môi trường kiểm thử, xây dựng từng bước đối chứng:

1. Giữ cấu hình như cũ và sửa duy nhất dữ kiện đã có bằng chứng sai.
2. Chạy lại luồng phù hợp, ghi nhận kết quả và trạng thái.
3. Kiểm tra trường hợp sai ban đầu vẫn được phát hiện theo yêu cầu.
4. Nếu lỗi còn tồn tại với đầu vào hợp lệ, tiếp tục điều tra lớp nguyên nhân tiếp theo.

## 4. Ca mua hàng: tăng dung sai không sửa được lượng hóa đơn sai

### 4.1. Dữ kiện

Giả sử quy trình của doanh nghiệp yêu cầu hóa đơn của ca này phải khớp lượng đã được xác nhận nhận hàng. Không có chấp thuận cho phần chưa nhận. Các số tiền sau là giá trị thuần, bỏ qua thuế và các khoản phụ để tập trung vào lượng.

| Dữ kiện | Giá trị |
|---|---:|
| Lượng đặt mua | 50 EA |
| Đơn giá trên đơn mua hàng | 200.000 VND/EA |
| Lượng nhận hàng đã kiểm tra | 50 EA |
| Lượng đã lập hóa đơn trước đó | 0 EA |
| Lượng người dùng đang nhập | 51 EA |
| Đơn giá đang nhập | 200.000 VND/EA |

Bảng đối chiếu học tập:

- Giá trị có căn cứ theo lượng nhận: 50 × 200.000 = **10.000.000 VND**.
- Giá trị đang nhập: 51 × 200.000 = **10.200.000 VND**.
- Phần vượt: 1 EA, tương ứng **200.000 VND**.

Đây là phép đối chiếu nghiệp vụ của ví dụ, không phải công thức thay thế cho logic của mọi tolerance key.

### 4.2. Đề xuất cần bác bỏ

Người xử lý đề nghị tăng dung sai để hóa đơn không còn bị chặn. Trước khi chấp nhận, cần trả lời: 51 EA có đúng với hóa đơn gốc và hàng thực nhận hay không?

Có ít nhất hai nhánh khác nhau:

- Hóa đơn gốc là 50 EA, người dùng gõ 51 EA: sửa dữ liệu nhập trước khi hạch toán. Không có cơ sở đổi cấu hình.
- Hóa đơn gốc thực sự ghi 51 EA nhưng hồ sơ nhận hàng chỉ xác nhận 50 EA: cần làm rõ với bên mua hàng, kho và nhà cung cấp. Không tự sửa thành 50 EA chỉ để hệ thống chấp nhận, cũng không mặc nhiên chấp nhận 51 EA.

Nếu kiểm đếm và hồ sơ sau đó chứng minh thực nhận 51 EA, cần đánh giá tính hợp lệ của phần giao thêm, cập nhật chứng từ liên quan qua quy trình được phép rồi đối chiếu lại. Không ghi thêm nhận hàng chỉ để tạo đủ lượng khớp hóa đơn.

Nếu hóa đơn đã hạch toán, hướng xử lý phải dựa trên trạng thái thực tế và quy trình điều chỉnh được áp dụng. Việc sửa ô nhập của một bản nháp và việc xử lý một hóa đơn đã ghi sổ là hai công việc khác nhau. Cần xác định chứng từ liên quan, lý do chặn, ảnh hưởng công nợ và bước điều chỉnh trước khi thực hiện.

### 4.3. Bằng chứng đóng ca

Ca chỉ đủ điều kiện đóng khi có:

1. Lượng đúng được xác nhận từ chứng từ gốc và bằng chứng nhận hàng.
2. Chứng từ cuối cùng phản ánh lượng và giá trị phù hợp với quyết định nghiệp vụ.
3. Trạng thái hạch toán và trạng thái thanh toán được kiểm tra riêng.
4. Không còn một chứng từ thử hoặc hóa đơn trùng chưa được xử lý.
5. Kiểm soát cho một lượng vượt không được chấp thuận vẫn hoạt động như yêu cầu.

Trong ca này, thay đổi dung sai không phải bằng chứng khắc phục. Bằng chứng chính là nguồn lượng đã được giải thích và chuỗi chứng từ đã được xử lý đúng.

## 5. Ca tài chính: không mở kỳ để che ngày hạch toán nhập nhầm

### 5.1. Dữ kiện

Giả sử công ty dùng năm tài chính trùng năm dương lịch. Chứng từ của ca học tập được kế toán xác nhận thuộc kỳ tháng 12/2026, ngày hạch toán đúng là 05/12/2026. Kỳ tháng 12 đang mở cho các tài khoản liên quan, tháng 11 đã đóng. Người dùng nhập nhầm 05/11/2026.

Trong SAP, ngày hạch toán là cơ sở xác định kỳ cho từng ledger theo thiết lập liên quan; kỳ cần hạch toán phải được mở. Vì vậy phải kiểm tra ngày nhập và quy tắc kỳ trước khi đề xuất mở thêm kỳ. [SAP Help – Determining Posting Periods When Posting](https://help.sap.com/doc/8353d7531a4d424de10000000a174cb4/700_SFIN3E%20006/en-US/1352d7531a4d424de10000000a174cb4.html).

### 5.2. Phân tích

| Nội dung | Kết luận của ca |
|---|---|
| Quy tắc nghiệp vụ | Hạch toán vào tháng 12/2026 |
| Đầu vào hiện tại | Ngày thuộc tháng 11/2026 |
| Hệ thống chặn do kỳ tháng 11 đóng | Phù hợp với trạng thái kiểm soát đã nêu |
| Hướng khắc phục | Sửa ngày nhập trước khi hạch toán và kiểm tra lại |
| Hướng không có căn cứ | Mở tháng 11 hoặc cả năm để người dùng đi tiếp |

Không đổi ngày theo cách “chọn ngày nào đang mở cũng được”. Ngày 05/12/2026 trong ví dụ có căn cứ nghiệp vụ độc lập; đó là lý do sửa.

Nếu tài liệu cho thấy nghiệp vụ thực sự phải ghi nhận vào tháng 11, giả định của ca đã thay đổi. Khi đó cần kế toán quyết định cách xử lý nghiệp vụ kỳ trước theo quy trình áp dụng. Có thể phát sinh nhu cầu mở lại một phạm vi kỳ phù hợp hoặc dùng cách xử lý khác được phê duyệt. Không dùng bài học này để kết luận rằng mọi kỳ đã đóng đều không bao giờ được mở lại.

### 5.3. Phạm vi ảnh hưởng cần thấy

Khi thực sự cần điều chỉnh kiểm soát kỳ, phải xác định nơi thiết lập được dùng chung. SAP mô tả một posting period variant có thể được gán cho nhiều company code; các công ty dùng chung sẽ chịu sự quản lý kỳ theo variant ấy. Vì vậy, một yêu cầu xuất phát từ một công ty không tự giới hạn được tác động của thay đổi. [SAP Learning – Defining Posting Periods in Financial Accounting](https://learning.sap.com/courses/customizing-financial-document-control/defining-posting-periods-in-financial-accounting).

Trong kiểm thử của ca nhập sai ngày, cần chứng minh ngày đúng được xử lý ở kỳ đúng và ngày sai thuộc kỳ đóng vẫn không được chấp nhận ngoài quy tắc. Chỉ kiểm tra “đã hạch toán được” là thiếu.

## 6. Ca logistics: xác minh vị trí và trình tự trước khi cho phép tồn âm

### 6.1. Dữ kiện

Giả sử cùng một vật tư, nhà máy và loại tồn kho có:

| Vị trí lưu kho | Tồn sổ đã xác minh | Tồn thực tế đã xác minh |
|---|---:|---:|
| A | 0 EA | 0 EA |
| B | 40 EA | 40 EA |

Nhu cầu xuất là 10 EA. Phiếu yêu cầu và nơi lấy hàng thực tế đều chỉ vị trí B, nhưng người dùng đang chọn A. Bỏ qua các kiểm tra khác để tập trung vào lựa chọn vị trí.

Nếu chỉ bật cho phép tồn âm tại phạm vi liên quan để xuất 10 EA từ A, hệ thống có thể phản ánh A là âm 10 EA trong khi B vẫn ghi 40 EA. Tổng đại số là 30 EA nhưng phân bố vị trí sai. Kho có thể mất khả năng dựa vào số liệu từng vị trí dù tổng lượng nhìn qua vẫn hợp lý.

### 6.2. Cách khắc phục đúng phạm vi

Do nguồn yêu cầu và nơi lấy thực tế đều là B, cần sửa lựa chọn chứng từ về B theo quy trình. Kết quả kỳ vọng của ca là A vẫn 0 EA, B còn 30 EA.

Nếu thực tế nghiệp vụ yêu cầu hàng phải đi từ B sang A rồi mới xuất, không thể bỏ qua bước di chuyển chỉ bằng cách đổi vị trí xuất. Khi ấy cần phản ánh đúng các bước di chuyển thực tế và chứng từ được yêu cầu. Hướng khắc phục phụ thuộc nghiệp vụ thực, không chỉ phụ thuộc vị trí nào có số dư.

Sau khi sửa, kiểm tra cả vị trí nguồn, lượng xuất, chứng từ vật tư và kết quả liên quan. Không dùng tổng tồn toàn nhà máy thay cho bằng chứng đúng vị trí.

### 6.3. Tồn âm có thể là một thiết kế có chủ đích

SAP mô tả trường hợp hàng đã có thực tế trong kho nhưng vì trình tự tổ chức, việc xuất được ghi nhận trước lần nhập tương ứng. Tồn âm có thể được dùng cho tình huống đó và cần các thiết lập phù hợp ở cấu hình và vật tư. Ảnh hưởng định giá cũng cần xem xét, nhất là với moving average price. Đây là một quyết định thiết kế cần kiểm soát; nó không giải thích được việc chọn nhầm vị trí trong ca trên. [SAP Learning – Allowing Negative Stock](https://learning.sap.com/courses/inventory-management-and-physical-inventory-in-sap-s-4hana/allowing-negative-stock).

Trước một đề xuất dùng tồn âm, hãy làm rõ: hàng có thật ở đâu, chứng từ nhập nào còn thiếu, ai sẽ ghi nhận, thời điểm hoàn tất là khi nào, cách theo dõi và đối chiếu ra sao. Nếu không giải thích được phần thiếu này, việc cho phép số dư âm chỉ dịch vấn đề sang bước sau.

## 7. Ca đơn vị tính: sửa nguồn quy đổi, không nới kiểm tra để hợp thức hóa lượng

### 7.1. Dữ kiện

Một hợp đồng đóng gói của ca học tập quy định **1 BOX = 12 EA**. Lượng mua được duyệt là 20 BOX. Trong thông tin mua hàng đang dùng có tỷ lệ cũ **1 BOX = 10 EA**, và đơn mua hàng của ca đã mang tỷ lệ này. Giả sử chưa có nhận hàng, hóa đơn hoặc chứng từ tiếp theo. Giá trị tiền không được dùng làm tiêu chí trong ca này.

| Nội dung | Theo quy cách được duyệt | Theo dữ liệu sai |
|---|---:|---:|
| Lượng đặt mua | 20 BOX | 20 BOX |
| Quy đổi | 12 EA/BOX | 10 EA/BOX |
| Lượng cơ sở tương ứng | 240 EA | 200 EA |

Sai lệch là **40 EA**. Hai màn hình đều có thể cùng hiện 20 BOX nên người chỉ nhìn lượng theo đơn vị đặt hàng dễ bỏ qua lỗi.

SAP phân biệt order unit với order price unit và có cơ chế dùng đơn vị, giá cùng hệ số quy đổi từ purchasing info record trong chứng từ mua hàng. Vì vậy, khi điều tra phải xem cả nguồn dữ liệu và giá trị thực tế trên chứng từ; một nhãn đơn vị giống nhau chưa đủ chứng minh hai lượng tương đương. [SAP Help – Units of Measure in Purchase Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD_PE/af9ef57f504840d2b81be8667206d485/af7eb65334e6b54ce10000000a174cb4.html).

### 7.2. Hướng xử lý

Trước hết xác nhận quy cách 12 EA/BOX áp dụng đúng vật tư, nhà cung cấp, bao gói và thời điểm của ca. Sau đó xác định nguồn nào đã cung cấp tỷ lệ 10 EA/BOX. Không vội sửa một định nghĩa đơn vị dùng chung nếu lỗi thực tế nằm ở tỷ lệ của một quan hệ mua hàng cụ thể.

Với giả định chưa có chứng từ tiếp theo, thực hiện thay đổi dữ liệu chủ và chứng từ nguồn qua quy trình được phép, kiểm tra các phê duyệt cần chạy lại nếu có. Đọc lại tỷ lệ ngay trên đơn mua hàng. Không mặc định rằng đổi nguồn dữ liệu sẽ tự sửa mọi chứng từ đã được tạo.

Kỳ vọng sau xử lý:

- Quy cách dùng cho giao dịch là 1 BOX = 12 EA.
- 20 BOX được đối chiếu thành 240 EA.
- Chứng từ nguồn có giá trị đúng trước khi tạo bước tiếp theo.
- Các quan hệ mua hàng khác không bị đổi tỷ lệ ngoài phạm vi.

Nếu đã có nhận hàng hoặc hóa đơn, không áp dụng nguyên xi nhánh xử lý này. Cần xem lịch sử chứng từ, lượng đã ghi nhận và khả năng điều chỉnh từng bước. Sửa dữ liệu chủ cho giao dịch tương lai và khắc phục hậu quả giao dịch cũ là hai phần việc cần theo dõi riêng.

### 7.3. Bài học sang kiểm soát chi phí

Nguyên tắc đơn vị cũng áp dụng khi phân tích chi phí. Ví dụ học tập độc lập: một phép tính sử dụng đơn giá 120.000 VND/giờ và thời lượng đúng 90 phút. Lượng tương đương là 1,5 giờ, nên giá trị đúng theo phép tính này là 180.000 VND.

Nếu một bảng đầu vào ghi số 90 dưới nhãn giờ, giá trị tính sẽ là 10.800.000 VND. Không giảm đơn giá xuống 2.000 VND/giờ để ép kết quả về 180.000 VND. Cách đó làm sai đơn giá dù tổng tiền của đúng một ca tình cờ khớp. Cần sửa đơn vị và lượng đầu vào. Đây là minh họa số học về kiểm soát dữ liệu, không mô tả một cơ chế tự quy đổi chung cho mọi quy trình CO.

## 8. Khi nào thay đổi cấu hình là cách khắc phục đúng?

Một thay đổi có cơ sở khi có thể trình bày đủ chuỗi lập luận sau:

1. Quy tắc nghiệp vụ đã được xác định và có người chịu trách nhiệm xác nhận.
2. Dữ liệu đại diện hợp lệ cho quy tắc ấy; thao tác và trình tự được kiểm chứng.
3. Cấu hình hiện tại tạo kết quả trái với quy tắc hoặc thiếu thiết lập cần có.
4. Giá trị đề xuất có lý do và phạm vi tác động rõ ràng.
5. Có tiêu chí kiểm thử cho ca hợp lệ, ca không hợp lệ và các luồng bị ảnh hưởng.
6. Có cách xử lý chứng từ đã tồn tại cùng trách nhiệm triển khai.

Ví dụ: sau khi thống nhất một chính sách chấp nhận sai lệch thương mại hợp lệ, nhóm mua hàng và kế toán xác định các ngưỡng kiểm soát cần được điều chỉnh. Nhu cầu này khác với việc nâng ngưỡng để bỏ qua một lượng nhập nhầm. Thay đổi cần xuất phát từ chính sách và dữ liệu đại diện cho nhiều trường hợp, không chỉ từ hóa đơn đang bị giữ.

Một ví dụ khác: dữ liệu vật tư đã được xác nhận thuộc đúng nhóm định giá, nghiệp vụ có căn cứ và tài khoản đích đã được kế toán thống nhất, nhưng thiết lập cho tổ hợp cần thiết chưa có. Khi đó có thể cần sửa cấu hình. Nếu phân loại vật tư thực tế đang sai, việc thêm cấu hình cho phân loại sai chưa phải cách giải quyết có cơ sở.

### 8.1. Mô tả đề xuất để người khác có thể đánh giá

| Nội dung cần ghi | Cách diễn đạt có thể kiểm chứng |
|---|---|
| Vấn đề | Dữ liệu hợp lệ nào bị xử lý sai, tại bước nào |
| Quy tắc yêu cầu | Kết quả nghiệp vụ phải có và người xác nhận |
| Nguyên nhân | Thiết lập nào không đáp ứng yêu cầu, bằng chứng so sánh |
| Thay đổi | Giá trị trước, giá trị sau và phạm vi sử dụng |
| Tác động | Luồng, tổ chức, dữ liệu và nhóm giao dịch có thể bị ảnh hưởng |
| Chứng từ hiện hữu | Giữ nguyên, đánh giá lại hay xử lý điều chỉnh theo quy trình nào |
| Kiểm thử | Đầu vào, kỳ vọng, kết quả thực tế cần ghi nhận |
| Triển khai | Người thực hiện, thứ tự, điều kiện dừng và cách khôi phục phù hợp |

Không dùng “đã sửa để chạy được” thay cho mô tả nguyên nhân. Người đọc cần thấy vì sao cùng thay đổi ấy đúng cho các giao dịch khác trong phạm vi.

### 8.2. Kiểm tra cả khả năng chấp nhận và khả năng ngăn sai

Một bộ kiểm thử hữu ích cần có ít nhất ba hướng:

- **Ca hợp lệ:** giao dịch đúng được xử lý đúng, kết quả cuối luồng khớp kỳ vọng.
- **Ca không hợp lệ:** đầu vào sai hoặc trường hợp ngoài chính sách vẫn bị phát hiện, chặn hoặc đưa vào trạng thái kiểm soát theo thiết kế.
- **Ca liên quan:** một luồng hoặc tổ chức dùng chung thiết lập vẫn cho kết quả đúng.

Ví dụ, sau thay đổi dung sai hợp lệ, không chỉ thử một hóa đơn được chấp nhận. Cần thử điểm nằm trong phạm vi chấp thuận, điểm vượt phạm vi và xác minh trạng thái thanh toán. Kỳ vọng phải dựa trên logic dung sai cụ thể của hệ thống đang dùng, không suy từ tên gọi.

Với kiểm soát kỳ, kiểm tra phạm vi ngày và tài khoản cần cho phép đồng thời kiểm tra ngày ngoài phạm vi. Với đơn vị tính, kiểm tra lượng theo cả hai đơn vị và một quan hệ không được thay đổi. Với xác định tài khoản, kiểm tra kết quả bút toán chứ không chỉ việc thông báo biến mất.

## 9. Chọn cách khắc phục theo trạng thái chứng từ

Cùng một dữ kiện sai có thể cần cách xử lý khác nhau tùy chứng từ đang ở đâu.

| Trạng thái đã xác minh | Trọng tâm xử lý |
|---|---|
| Chưa lưu | Sửa đầu vào và kiểm tra lại nguồn dữ liệu |
| Đã lưu nhưng chưa hạch toán hoặc chưa hoàn tất bước nghiệp vụ | Xem loại trạng thái, khả năng sửa và yêu cầu phê duyệt của quy trình |
| Đã hạch toán hoặc đã phát sinh chứng từ tiếp theo | Xác định chuỗi liên quan; chọn cách điều chỉnh, đảo hoặc chứng từ bổ sung được phép |
| Đã thanh toán, tất toán hoặc đã đưa vào xử lý kỳ | Đánh giá thêm các bước phụ thuộc và trách nhiệm kế toán trước khi thực hiện |
| Giao dịch tương lai chưa phát sinh | Sửa nguồn hoặc quy tắc và kiểm thử để ngăn tái diễn |

Bảng này định hướng điều tra, không khẳng định mọi loại chứng từ đều cho phép sửa hay đảo theo cùng cách.

Đặc biệt, hãy tách ba câu hỏi:

1. Nguồn dữ liệu hoặc cấu hình đã được sửa để các giao dịch sau đúng chưa?
2. Những chứng từ sai đã tạo trước đó đã được nhận diện và xử lý chưa?
3. Người dùng có hiểu cách thực hiện đúng để không lặp lại lỗi không?

Chỉ sửa dữ liệu chủ có thể hoàn thành câu hỏi thứ nhất mà bỏ ngỏ câu hỏi thứ hai. Chỉ đào tạo lại người dùng cũng không tự sửa bút toán đã ghi. Một kế hoạch khắc phục hoàn chỉnh cần ghi rõ cả phần ngăn tái diễn lẫn phần xử lý hậu quả hiện có.

## 10. Quy trình làm việc khi nhận yêu cầu “đổi cấu hình cho qua”

### Bước 1 — Diễn đạt lại yêu cầu thành kết quả nghiệp vụ

Thay vì nhận câu “tắt lỗi này”, ghi “giao dịch nào cần được xử lý, lượng và giá trị đúng là bao nhiêu, ở tổ chức và kỳ nào”. Nhờ vậy, cuộc trao đổi có tiêu chí chung.

### Bước 2 — Giữ lại dữ liệu trước thay đổi

Lưu thông báo, đầu vào, trạng thái, tham chiếu và giá trị thiết lập liên quan theo quy trình quản lý bằng chứng của dự án. Tránh ghi đè mất dấu vết rồi không còn biết vấn đề ban đầu là gì.

### Bước 3 — Xác minh nguồn và điểm sai đầu tiên

Đối chiếu hồ sơ thực tế, dữ liệu chủ, chứng từ và kết quả. Với dữ liệu được sao chép hoặc tích hợp, xác định giá trị tại thời điểm tạo chứng từ và nơi cung cấp nó.

### Bước 4 — Chọn lớp xử lý phù hợp

Nếu sai nhập liệu, sửa theo trạng thái chứng từ. Nếu sai dữ liệu chủ, sửa đúng phạm vi và đánh giá giao dịch đã tạo. Nếu sai thao tác, hoàn tất đúng trình tự. Nếu dữ liệu đúng nhưng cấu hình trái quy tắc, lập đề xuất thay đổi có bằng chứng. Nếu chưa phân loại được, tiếp tục điều tra thay vì thử nhiều thay đổi trên cùng một ca.

### Bước 5 — Kiểm thử theo kết quả và kiểm soát

So sánh lượng, đơn vị, giá trị, tổ chức, kỳ, tài khoản, đối tượng chi phí và trạng thái phù hợp với nghiệp vụ. Bổ sung ca phản chứng để bảo đảm cách sửa không mở đường cho đầu vào sai.

### Bước 6 — Xử lý dữ liệu đã phát sinh và bàn giao

Xác định những chứng từ bị ảnh hưởng từ trước, ai chịu trách nhiệm xử lý, bước nào còn treo và tài liệu nào cần cập nhật. Đóng vấn đề khi tiêu chí hoàn tất đã đạt, không đóng chỉ vì không còn cuộc gọi hỗ trợ.

Một ghi nhận kết luận ngắn có thể theo mẫu:

> Hiện tượng: …  
> Kết quả nghiệp vụ cần có: …  
> Nguyên nhân được chứng minh: …  
> Bằng chứng xác nhận và bằng chứng loại trừ: …  
> Cách khắc phục cùng phạm vi: …  
> Chứng từ hiện hữu cần xử lý: …  
> Ca kiểm thử, kết quả và trạng thái còn lại: …  
> Người xác nhận hoàn tất: …

## 11. Bài tập tự thực hành

Hãy phân loại nguyên nhân, chọn bước tiếp theo và nêu bằng chứng cần có. Không giả định rằng mọi đề xuất thay đổi đều phải được thực hiện.

### Bài 1 — Hóa đơn vượt lượng

Một đơn mua hàng có 80 EA, đơn giá 150.000 VND/EA; đã nhận đúng 80 EA, chưa có hóa đơn trước. Hóa đơn gốc của nhà cung cấp ghi 80 EA nhưng bản nhập hiện tại là 88 EA, cùng đơn giá. Chứng từ chưa hạch toán. Người dùng đề nghị tăng dung sai.

1. Chênh lệch lượng và giá trị đang nhập là bao nhiêu?
2. Lớp nguyên nhân nào đã có bằng chứng?
3. Cần sửa gì và kiểm tra lại những gì trước khi kết thúc?

### Bài 2 — Kỳ đóng

Công ty có năm tài chính trùng năm dương lịch. Ngày hạch toán được kế toán xác nhận là 10/12/2026 nhưng người dùng nhập 10/10/2026. Tháng 10 đóng, tháng 12 mở cho các tài khoản của giao dịch. Chưa hạch toán.

1. Việc hệ thống chặn có chứng minh cấu hình sai không?
2. Vì sao sửa ngày về tháng 12 có cơ sở trong ca này?
3. Nếu hồ sơ sau đó chứng minh nghiệp vụ thuộc tháng 10, bước xử lý phải thay đổi thế nào?

### Bài 3 — Đơn vị và chứng từ đã tạo

Quy cách đúng là 1 PACK = 8 EA. Một đơn mua hàng đặt 30 PACK nhưng đang có tỷ lệ 1 PACK = 6 EA. Thông tin mua hàng nguồn đã được sửa về 8 EA/PACK; chưa có nhận hàng hoặc hóa đơn. Một người kết luận không cần kiểm tra đơn mua hàng nữa.

1. Lượng đúng và lượng theo tỷ lệ sai là bao nhiêu?
2. Kết luận trên còn thiếu bằng chứng nào?
3. Cần kiểm tra gì để tránh đổi một nguồn dùng chung quá rộng?

### Bài 4 — Kết quả có vẻ đúng

Một bảng phân tích học tập dùng đơn giá 90.000 VND/giờ. Thời lượng thật là 120 phút, nhưng người lập ghi 120 giờ. Họ đề nghị đổi đơn giá thành 1.500 VND/giờ để kết quả tổng tiền bằng kỳ vọng.

1. Giá trị đúng theo thời lượng thật là bao nhiêu?
2. Vì sao tổng tiền khớp sau đề xuất chưa chứng minh đề xuất đúng?
3. Nêu một ca đối chứng có thể bộc lộ sai đơn giá này.

### Bài 5 — Thay đổi có thể hợp lệ

Nhóm nghiệp vụ cung cấp chính sách mới đã thống nhất, bộ dữ liệu hợp lệ và bằng chứng quy tắc hiện tại không đáp ứng. Họ yêu cầu thay đổi một thiết lập dùng chung cho hai công ty.

1. Có thể bác bỏ chỉ vì yêu cầu là thay đổi cấu hình không?
2. Cần bổ sung những gì để đề xuất có thể kiểm thử và triển khai?
3. Vì sao chỉ thử tại công ty phát sinh yêu cầu là thiếu?

## 12. Gợi ý tự đối chiếu

### Bài 1

Lượng nhập vượt 8 EA. Giá trị đúng là 80 × 150.000 = **12.000.000 VND**; giá trị đang nhập là 88 × 150.000 = **13.200.000 VND**; chênh **1.200.000 VND**.

Hóa đơn gốc và nhận hàng cùng xác nhận 80 EA nên đã có bằng chứng sai dữ liệu nhập. Sửa lượng trong chứng từ chưa hạch toán theo quy trình, kiểm tra lại đơn giá, tham chiếu, giá trị và trạng thái. Không tăng dung sai. Sau xử lý vẫn cần xác minh không tạo chứng từ trùng và kiểm soát với lượng vượt ngoài chính sách còn đúng.

### Bài 2

Thông báo chặn phù hợp với ngày nhập rơi vào kỳ đóng, chưa chứng minh cấu hình sai. Cơ sở sửa là ngày 10/12/2026 đã được kế toán xác nhận cho nghiệp vụ này, không phải chỉ vì tháng 12 đang mở.

Nếu nghiệp vụ thực sự thuộc tháng 10, cần xem lại quyết định hạch toán với kế toán và quy trình xử lý kỳ trước. Không tự chuyển ngày sang kỳ mở hay mở cả năm. Nếu phát sinh yêu cầu điều chỉnh kiểm soát kỳ, phải xác định phạm vi, trách nhiệm và các tác động dùng chung.

### Bài 3

Lượng đúng là 30 × 8 = **240 EA**. Theo tỷ lệ sai là 30 × 6 = **180 EA**. Chênh lệch **60 EA**.

Đã sửa thông tin nguồn chưa chứng minh đơn mua hàng hiện có đã mang tỷ lệ đúng. Cần đọc giá trị trên chính đơn mua hàng, xử lý thay đổi nếu cần qua quy trình phù hợp, rồi kiểm tra lại 30 PACK tương ứng 240 EA trước bước tiếp theo. Đồng thời xác minh quan hệ vật tư, nhà cung cấp, quy cách và thời hạn áp dụng; không đổi định nghĩa dùng chung khi vấn đề chỉ thuộc một quan hệ cụ thể.

### Bài 4

120 phút = 2 giờ. Giá trị đúng là 2 × 90.000 = **180.000 VND**. Khi ghi sai 120 giờ, giá trị với đơn giá đúng là **10.800.000 VND**.

Đơn giá 1.500 VND/giờ chỉ bù trừ một lỗi lượng bằng một lỗi đơn giá. Một ca có thời lượng đúng 1 giờ sẽ chỉ cho 1.500 VND thay vì 90.000 VND. Cần giữ đơn giá có căn cứ, sửa lượng và đơn vị, sau đó tính lại.

### Bài 5

Không bác bỏ chỉ vì đây là thay đổi cấu hình. Dữ liệu hợp lệ và chính sách đã thống nhất là cơ sở để xem xét.

Cần mô tả giá trị trước/sau, nguyên nhân, phạm vi dùng chung, tiêu chí kết quả, ca hợp lệ và không hợp lệ, chứng từ hiện hữu, thứ tự triển khai và điều kiện dừng. Hai công ty dùng chung thiết lập đều thuộc phạm vi đánh giá. Thử tại một công ty chưa chứng minh công ty còn lại vẫn hoạt động đúng.

## 13. Các điểm cần nhớ khi xử lý thực tế

- Bắt đầu từ kết quả nghiệp vụ đúng và bằng chứng, rồi mới chọn nơi sửa.
- Thông báo biến mất, chứng từ lưu được và bút toán phát sinh là các dấu hiệu khác nhau; cần kiểm tra kết quả cuối luồng.
- Sửa sai ở nguồn không tự chứng minh mọi chứng từ cũ đã được khắc phục.
- Một tổng tiền khớp có thể che lượng, đơn vị, tổ chức hoặc tài khoản sai.
- Thay đổi cấu hình cần đại diện cho quy tắc đúng trong toàn phạm vi ảnh hưởng.
- Kiểm thử phải chứng minh giao dịch hợp lệ được xử lý và giao dịch ngoài quy tắc vẫn được kiểm soát.
- Khi nguyên nhân là dữ liệu hay cách thực hiện, hãy sửa đúng phần đó và theo dõi hậu quả đã phát sinh.

Năng lực của người làm SAP Functional thể hiện ở khả năng giải thích được vì sao dữ liệu đi qua từng bước và vì sao kết quả cuối cùng đúng. Một cấu hình tốt giữ được quy tắc nghiệp vụ; một cách khắc phục tốt giải quyết được nguyên nhân mà bằng chứng đã chỉ ra.
