# Kiểm chứng tham chiếu cùng mức phụ thuộc nhà cung cấp khi lựa chọn ERP

## 1. Vì sao không thể chỉ dựa vào bản demo và báo giá?

Trong triển khai **ERP_IMPLEMENTATION**, lựa chọn giải pháp ảnh hưởng lâu dài đến quy trình, dữ liệu, tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử liên phòng ban, chuyển đổi hệ thống và khả năng hỗ trợ vận hành. Một phần mềm có thể trình diễn tốt nhưng vẫn gây khó khăn khi đưa vào môi trường có dữ liệu không đồng nhất, quy trình phê duyệt phức tạp hoặc nhiều ứng dụng cần kết nối.

Hai hoạt động bổ trợ nhau trong giai đoạn lựa chọn:

- **Kiểm chứng tham chiếu (reference checking):** tìm bằng chứng từ khách hàng đã sử dụng sản phẩm và dịch vụ triển khai để xác nhận những tuyên bố của nhà cung cấp về khả năng đáp ứng, nỗ lực triển khai, vận hành, hỗ trợ và chi phí thực tế.
- **Đánh giá mức phụ thuộc nhà cung cấp (vendor dependency/lock-in):** xác định doanh nghiệp sẽ khó thay đổi sản phẩm, đối tác triển khai, nhà cung cấp hạ tầng hoặc mô hình vận hành đến mức nào; chi phí, thời gian và rủi ro của việc thay đổi đó là gì.

Hai câu hỏi cần trả lời là: **“Giải pháp đã làm được điều tương tự trong môi trường thực tế chưa?”** và **“Sau khi chọn, doanh nghiệp có đủ khả năng kiểm soát, vận hành, mở rộng hoặc chuyển đổi khi cần không?”**

Một tham chiếu tích cực giúp củng cố niềm tin, nhưng không đảm bảo thành công cho dự án của mình. Ngược lại, phụ thuộc vào một nhà cung cấp không mặc nhiên là sai: một số phụ thuộc được chấp nhận để đổi lấy mức tích hợp, trách nhiệm hỗ trợ hoặc tốc độ triển khai tốt hơn. Điều quan trọng là **hiểu rõ, đo lường, giới hạn và phê duyệt** rủi ro trước khi ký cam kết lớn.

| Nội dung | Kiểm chứng tham chiếu | Đánh giá phụ thuộc |
|---|---|---|
| Câu hỏi chính | Những gì nhà cung cấp nói đã xảy ra trong thực tế thế nào? | Nếu cần đổi đối tác, đổi dịch vụ hoặc rời hệ thống, điều gì gây khó? |
| Đối tượng đánh giá | Sản phẩm ERP, đối tác triển khai, đội hỗ trợ, lịch sử dự án | Dữ liệu, cấu hình, tùy chỉnh, tích hợp, hợp đồng, năng lực nội bộ |
| Nguồn bằng chứng | Khách hàng hiện tại/cũ, hồ sơ nghiệm thu, tình huống sử dụng, vận hành thực tế | Thử xuất dữ liệu, thử API, tài liệu kỹ thuật, điều khoản hợp đồng, báo giá dịch vụ thoát |
| Kết quả | Điểm phù hợp và độ tin cậy của tuyên bố | Ma trận rủi ro phụ thuộc, biện pháp giảm thiểu và điều kiện ký kết |

## 2. Xác định trước những tuyên bố cần kiểm chứng

Đừng hỏi khách hàng tham chiếu chung chung rằng “phần mềm có tốt không?”. Trước tiên phải liên kết việc kiểm chứng với **mục tiêu kinh doanh, yêu cầu trọng yếu và rủi ro triển khai**.

Ví dụ, công ty phân phối cần giảm đơn hàng phải sửa vì sai tồn. Nhà cung cấp tuyên bố “đồng bộ tồn kho theo thời gian thực”, “đã triển khai cho hàng trăm doanh nghiệp” và “go-live trong ba tháng”. Đây là ba loại tuyên bố khác nhau:

1. **Khả năng sản phẩm:** tồn kho cập nhật theo những sự kiện nào, độ trễ ra sao, có giữ hàng và xử lý lỗi gửi lại không?
2. **Kinh nghiệm thực hiện:** tham chiếu nào có số kho, lượng đơn, hệ thống bán hàng ngoài ERP và dữ liệu phức tạp tương đương?
3. **Năng lực triển khai:** ba tháng được tính từ khi nào, gồm những phân hệ nào, loại trừ tùy chỉnh/migration nào, ai chịu trách nhiệm làm sạch dữ liệu?

Lập **sổ giả định và tuyên bố cần xác minh**:

| Mã | Tuyên bố/giả định | Tác động nếu sai | Bằng chứng cần lấy |
|---|---|---|---|
| REF-01 | ERP xử lý đồng bộ đơn–kho mà không ghi trùng khi kết nối gián đoạn | Sai tồn, đơn trùng, tác động công nợ | Khách hàng có tình huống tương tự; kịch bản POC kiểm tra retry và đối soát |
| REF-02 | Đối tác đã từng chuyển số dư kế toán và đơn mở với quy mô tương đương | Sai số dư hoặc lùi go-live | Tham chiếu về phạm vi migration, lỗi đối soát và thời gian ổn định |
| REF-03 | Nâng cấp phiên bản không làm hỏng tùy chỉnh chính | Gián đoạn vận hành, chi phí bảo trì tăng | Lịch sử hai lần nâng cấp, loại tùy chỉnh, kết quả kiểm thử hồi quy |
| LOCK-01 | Doanh nghiệp có thể xuất dữ liệu đầy đủ khi kết thúc hợp đồng | Mất khả năng chuyển đổi nền tảng | Điều khoản xuất dữ liệu; kiểm thử xuất bản ghi và tệp đính kèm |
| LOCK-02 | Đối tác khác có thể tiếp quản việc hỗ trợ | Phụ thuộc đội dự án ban đầu | Quyền truy cập cấu hình, tài liệu bàn giao, chứng chỉ/kỹ năng thị trường |

Mỗi mục phải có **chủ sở hữu, mức quan trọng, nguồn kiểm chứng, kết luận và phần chưa chắc chắn**. Tuyên bố chưa được xác minh không nên chuyển thành “đã đáp ứng” chỉ dựa trên trả lời của bộ phận bán hàng.

## 3. Lựa chọn khách hàng tham chiếu có tính đại diện

### 3.1. Phân biệt các loại tham chiếu

- **Khách hàng do nhà cung cấp giới thiệu:** dễ sắp xếp, thường có câu chuyện triển khai tích cực; cần nhận biết thiên lệch lựa chọn.
- **Khách hàng do đối tác triển khai giới thiệu:** hữu ích để đánh giá đội dự án và cách xử lý tình huống, nhưng có thể phụ thuộc quan hệ thương mại.
- **Tham chiếu do doanh nghiệp chủ động tìm:** từ mạng lưới ngành nghề hoặc cộng đồng người dùng; có thể phản ánh trải nghiệm khác, nhưng cần xác thực danh tính và sự tương đồng.
- **Hồ sơ dự án/case study công khai:** giúp hình dung bối cảnh, song là tài liệu tiếp thị nếu thiếu số liệu độc lập và người xác nhận.
- **Nhóm đã ngừng hoặc chuyển đổi giải pháp:** nếu tiếp cận hợp lệ, có thể giúp nhận diện chi phí rời hệ thống, nguyên nhân thay đổi và khó khăn bàn giao.

Không mặc định phản hồi tiêu cực là đúng hoặc đánh giá tích cực là quảng cáo. Cần đối chiếu với **phạm vi, thời điểm, phiên bản, vai trò người trả lời và dữ liệu hỗ trợ**.

### 3.2. Lấy mẫu theo mức tương đồng rủi ro

Không nhất thiết phải cùng ngành nghề đến từng chi tiết, nhưng các khía cạnh trọng yếu nên so sánh được:

| Tiêu chí | Vì sao quan trọng? | Câu hỏi kiểm tra |
|---|---|---|
| Quy trình và mô hình kinh doanh | Các luồng mua–kho–bán–kế toán có khác đáng kể không? | Tham chiếu có dùng quy trình đầu–cuối tương tự không? |
| Quy mô giao dịch | Tác động đến hiệu năng và hỗ trợ | Có bao nhiêu đơn/ngày, kho, người dùng đồng thời? |
| Phạm vi địa lý/pháp nhân | Ảnh hưởng thuế, tiền tệ, báo cáo, phân quyền | Có đa công ty, đa tiền tệ, nhiều kỳ kế toán không? |
| Hệ sinh thái tích hợp | Rủi ro kết nối với ứng dụng ngoài ERP | Có POS, thương mại điện tử, WMS, ngân hàng, BI? |
| Dữ liệu đầu vào | Ảnh hưởng độ khó migration | Có dữ liệu mã trùng, nhiều hệ thống nguồn, số dư mở? |
| Mô hình triển khai | Cloud/on-premise, bản sản phẩm, mức tùy chỉnh khác nhau | Có cùng phiên bản và mô hình vận hành dự định mua không? |
| Độ trưởng thành vận hành | Phân biệt trải nghiệm lúc go-live với vận hành lâu dài | Đã qua bao nhiêu kỳ khóa sổ và đợt nâng cấp? |
| Vai trò người trả lời | Quản lý dự án, người sử dụng, CNTT thấy các vấn đề khác nhau | Người này trực tiếp tham gia giai đoạn nào? |

Một cách chọn mẫu thực tế là tìm **ba đến năm trường hợp có hồ sơ đủ sâu** nếu điều kiện cho phép; con số này chỉ mang tính gợi ý, không phải ngưỡng bắt buộc. Nên có ít nhất một khách hàng đã vận hành ổn định và một trường hợp có độ phức tạp tương tự rủi ro lớn nhất của dự án. Không thay chất lượng phỏng vấn bằng số lượng tên doanh nghiệp.

**Ví dụ:** Một nhà máy triển khai ERP cho sản xuất theo lô không phải bằng chứng đủ mạnh cho khả năng xử lý hoàn trả hàng tại chuỗi bán lẻ. Tuy nhiên, nhà máy đó có thể là tham chiếu phù hợp để hỏi về phân quyền, đối soát tồn hoặc hỗ trợ sau khi nâng cấp.

### 3.3. Bảo đảm tính hợp lệ và đạo đức tiếp cận

Xin phép trước khi liên hệ và ghi âm; không đòi hỏi khách hàng chia sẻ giá hợp đồng, dữ liệu cá nhân, bí mật kinh doanh hoặc tài liệu thuộc nghĩa vụ bảo mật. Có thể hỏi **khoảng giá, tỷ lệ biến động, loại chi phí phát sinh và bài học rút ra** thay cho thông tin nhạy cảm. Tốt nhất nên trao đổi trực tiếp với người từng chịu trách nhiệm triển khai và người hiện đang vận hành, thay vì chỉ dựa vào người phát ngôn thương mại.

## 4. Quy trình kiểm chứng tham chiếu từ đầu đến cuối

### Bước 1: Chuẩn bị giả thuyết, dữ kiện và mức kỳ vọng

Chọn 5–10 rủi ro quan trọng nhất từ hồ sơ yêu cầu: kiểm soát tồn kho, định giá, tích hợp, đối soát dữ liệu, thời gian khóa sổ, phân quyền, mức tùy chỉnh, chất lượng đối tác, hỗ trợ sản xuất và năng lực nâng cấp. Với mỗi rủi ro, xác định câu hỏi, chỉ dấu cần quan sát và tiêu chí bằng chứng.

### Bước 2: Kiểm tra thông tin nền

Ghi nhận tổ chức tham chiếu, ngành, quy mô, số năm sử dụng, phiên bản sản phẩm, phạm vi phân hệ, số địa điểm/pháp nhân, số hệ thống tích hợp, vai trò người phỏng vấn và tên đối tác đã thực sự triển khai. Xác minh xem nhóm được đánh giá có phải **đúng đội/đối tác** dự kiến thực hiện dự án của mình hay không.

### Bước 3: Phỏng vấn theo kịch bản có câu hỏi mở

Khuyến khích hỏi về **giao dịch cụ thể, tình huống lỗi và cách xử lý**, thay vì chỉ xin điểm hài lòng. Nếu có thể, thực hiện một phần trao đổi không có nhân viên bán hàng của nhà cung cấp hiện diện, với sự đồng ý của bên tham chiếu.

### Bước 4: Tam giác hóa bằng chứng

Đối chiếu câu trả lời với tình huống thử nghiệm của chính doanh nghiệp (POC), tài liệu kỹ thuật, SLA, mô hình tích hợp, bảng giá, điều khoản dữ liệu và các tham chiếu khác. Khi một tuyên bố quan trọng chưa có chứng cứ, ghi mức độ chắc chắn thấp và xác định hành động xác minh bổ sung.

### Bước 5: Tổng hợp phát hiện và yêu cầu phản hồi

Lập bản ghi theo cấu trúc: câu hỏi → lời kể → điều kiện áp dụng → bằng chứng → kết luận → rủi ro còn lại. Cho nhà cung cấp cơ hội giải thích chênh lệch bằng dữ kiện, nhưng giữ nguyên nguồn phát biểu và lịch sử thay đổi. Không gộp các phản hồi mâu thuẫn thành một câu “đều đánh giá tốt”.

### Bước 6: Gắn kết quả vào quyết định lựa chọn

Chuyển các phát hiện thành điểm chấm có giải thích, điều kiện đàm phán hoặc tiêu chí phải đạt trước khi ký. Nếu phát hiện rủi ro không thể khắc phục và nằm trong nhóm bắt buộc, dừng phương án dù điểm trung bình cao.

~~~text
Tuyên bố của nhà cung cấp
    ↓
Chọn tham chiếu phù hợp và xác minh bối cảnh
    ↓
Hỏi tình huống thực tế + thu nhận chứng cứ được phép chia sẻ
    ↓
Đối chiếu POC / hợp đồng / tài liệu / các tham chiếu khác
    ↓
Chấm mức độ tin cậy + ghi rủi ro chưa giải quyết
    ↓
Quyết định: chấp nhận / yêu cầu cam kết / thử thêm / loại phương án
~~~

## 5. Bộ câu hỏi phỏng vấn tham chiếu ERP

### 5.1. Phạm vi, lịch trình và chênh lệch ban đầu

1. Ban đầu quý công ty triển khai những phân hệ, pháp nhân, kho và giao diện nào? Phần nào để lại cho giai đoạn sau?
2. Thời gian dự kiến so với thực tế từ bắt đầu khảo sát đến go-live là bao lâu? Mốc nào bị kéo dài, vì sao?
3. Có những chênh lệch fit–gap nào buộc phải thay đổi quy trình, cấu hình hoặc phát triển thêm?
4. Những giả định của nhà cung cấp khi bán hàng hóa ra không phù hợp nhất ở đâu?
5. Đội triển khai thực tế gồm ai; bao nhiêu thành viên chủ chốt thay đổi trong dự án?

### 5.2. Dữ liệu, tích hợp và kiểm soát

6. Khâu di chuyển dữ liệu khó nhất là danh mục, số dư hay giao dịch mở? Ai làm sạch và ai ký xác nhận đối soát?
7. Có từng phát sinh sai lệch số dư, trùng đơn hoặc mất trạng thái giữa hệ thống? Phát hiện bằng công cụ và quy trình nào?
8. Các tích hợp sử dụng API chính thức, middleware hay tùy chỉnh trực tiếp? Khi API đổi phiên bản, ai sửa và chi phí ra sao?
9. Việc phân quyền và phân tách nhiệm vụ có đáp ứng yêu cầu kiểm soát thực tế không? Những ngoại lệ nào phải xử lý thủ công?
10. Bao lâu sau go-live thì khóa sổ, đối soát hoặc xử lý đơn hàng đạt mức ổn định?

### 5.3. Kiểm thử, chuyển đổi và sử dụng thật

11. Có ca SIT/UAT quan trọng nào bị bỏ sót rồi thành sự cố production không?
12. Đã phải diễn tập cutover bao nhiêu lần? Có điều kiện nào dẫn đến hoãn go-live?
13. Người dùng mất bao lâu để làm chủ quy trình mới; khối lượng Excel hoặc tác vụ ngoài hệ thống còn bao nhiêu?
14. Nếu được làm lại, quý công ty sẽ thay đổi kế hoạch dữ liệu, nhân lực nội bộ hoặc chính sách thay đổi như thế nào?

### 5.4. Dịch vụ, chi phí và khả năng thay đổi

15. Sau hypercare, lỗi nghiêm trọng được hỗ trợ thực tế nhanh đến đâu so với SLA?
16. Có thay đổi đội hỗ trợ hoặc nhà triển khai không? Tài liệu bàn giao đủ để đội mới tiếp nhận chứ?
17. Những khoản chi nào phát sinh sau ký hợp đồng: bản quyền, người dùng mới, API, dung lượng, báo cáo, nâng cấp, tùy chỉnh, hỗ trợ?
18. Đã nâng cấp ERP lần nào? Mất bao lâu để kiểm thử và sửa tùy chỉnh/tích hợp?
19. Có từng thử xuất toàn bộ dữ liệu hoặc chuyển một phân hệ sang hệ thống khác? Dữ liệu và metadata lấy được đầy đủ không?
20. Nếu không có hợp đồng độc quyền hoặc nghĩa vụ bảo mật cản trở việc trả lời, điều kiện nào sẽ khiến quý công ty thay đối tác hoặc rời giải pháp?

Các câu hỏi nên đi theo một giao dịch và sự kiện có thật. Ví dụ, sau khi nghe “thường ít lỗi tích hợp”, hãy hỏi: “Lần mất kết nối gần nhất diễn ra khi nào? Mất bao lâu để phát hiện và đối soát các đơn chưa cập nhật?”.

## 6. Phân tích chất lượng bằng chứng và tránh thiên lệch

| Dạng phản hồi | Độ tin cậy tương đối | Cách xử lý |
|---|---|---|
| “Dự án thành công tuyệt đối” không có phạm vi, thời gian hoặc ví dụ | Thấp | Yêu cầu mô tả tình huống cụ thể; không dùng làm chứng cứ định lượng. |
| “Go-live sau 4 tháng” có ngày và phạm vi nhưng không gồm tích hợp ngoài ERP | Trung bình | Ghi rõ giới hạn, so với phạm vi dự án của mình. |
| “SIT phát hiện lỗi đồng bộ; đội dự án sửa và retest”, có mô tả nguyên nhân và cách kiểm chứng | Khá mạnh | Kiểm tra tương đồng kiến trúc và xác thực với POC nếu quan trọng. |
| Kết quả trước–sau về khóa sổ/tồn kho, công thức nhất quán, người nghiệp vụ xác nhận | Mạnh cho bối cảnh được đo | Lưu kỳ đo, phạm vi và điều kiện; không tự động áp cho doanh nghiệp khác. |
| Hai khách hàng báo chất lượng hỗ trợ trái chiều | Chưa kết luận | So sánh gói SLA, thị trường, thời kỳ và đội hỗ trợ thực tế. |

Các thiên lệch cần chủ động nhận diện:

- **Selection bias:** nhà cung cấp chỉ giới thiệu khách hàng hài lòng hoặc dự án dễ.
- **Survivorship bias:** chỉ nghe doanh nghiệp còn sử dụng, bỏ qua dự án thất bại hoặc đã chuyển nền tảng.
- **Recency/version bias:** tham chiếu chạy phiên bản cũ hoặc mới với đặc tính khác bản đang lựa chọn.
- **Role bias:** người quản lý quan tâm ngân sách trong khi người dùng quan tâm thao tác và đội CNTT quan tâm bảo trì.
- **Attribution bias:** thành công hoặc thất bại có thể do chất lượng dữ liệu, quản trị nội bộ, đối tác triển khai hoặc sản phẩm; không tự quy mọi thứ cho một bên.

Đánh giá bằng **mức tin cậy** bên cạnh điểm số: “Đã xác minh”, “Có bằng chứng nhưng chưa đầy đủ”, “Chỉ là lời kể”, “Chưa kiểm chứng”. Số điểm cao với bằng chứng yếu cần được xem xét lại.

## 7. Phụ thuộc nhà cung cấp xuất hiện ở những đâu?

**Vendor lock-in** không chỉ là khó xuất dữ liệu; đó còn là tình trạng việc thay đổi hoặc tiếp quản hệ thống cần chi phí, kiến thức, quyền truy cập, thời gian hoặc sự đồng ý vượt quá khả năng chủ động của doanh nghiệp.

| Loại phụ thuộc | Tín hiệu cần chú ý | Cách kiểm chứng | Cách giảm thiểu |
|---|---|---|---|
| **Dữ liệu** | Chỉ xuất được báo cáo PDF; mất quan hệ bản ghi, nhật ký, tệp đính kèm hoặc mã gốc | Thử xuất dữ liệu chủ, giao dịch, trạng thái, audit trail, attachment và đối soát | Điều khoản quyền dữ liệu; định dạng mở, từ điển dữ liệu, lịch xuất thử định kỳ |
| **Tích hợp** | API đóng, giới hạn không rõ, chỉ một nhà cung cấp biết mapping | Kiểm tra tài liệu API, giới hạn, cơ chế lỗi, versioning và POC | API có hợp đồng kỹ thuật rõ, lưu mapping và kiến trúc tích hợp do doanh nghiệp sở hữu |
| **Tùy chỉnh** | Logic quan trọng viết trong mã độc quyền, chỉ đối tác ban đầu chỉnh sửa | Kiểm kê script, extension, quyền quản trị, tài liệu và thử bàn giao | Ưu tiên cấu hình chuẩn, đóng gói tùy chỉnh, tài liệu và quyền truy cập được quy định |
| **Kiến thức vận hành** | Không có runbook, quy trình duyệt quyền hoặc lịch đối soát | Thử để đội nội bộ tiếp nhận một ca sự cố theo tài liệu | Đào tạo key users, đội hỗ trợ nội bộ, tài liệu bàn giao có kiểm tra |
| **Hợp đồng và chi phí** | Điều khoản tăng phí khó dự đoán, chi phí API/xuất dữ liệu cao, thời gian báo trước ngắn | Phân tích bảng giá, hợp đồng, điều kiện gia hạn/chấm dứt | Khung tăng giá, minh bạch các loại phí, hỗ trợ chuyển đổi và thời hạn lấy dữ liệu |
| **Hệ sinh thái đối tác** | Chỉ một đơn vị được phép bảo trì, thiếu chuyên gia thị trường | Khảo sát đối tác thay thế đủ năng lực và quyền hệ thống | Quyền thuê đối tác khác, tài liệu kỹ thuật, chứng nhận và kế hoạch đào tạo |
| **Hạ tầng/dịch vụ cloud** | Không rõ vùng lưu dữ liệu, thời gian khôi phục, quy trình rời tenant | Thẩm định SLA, backup, export, kế hoạch khôi phục và xóa dữ liệu | Ràng buộc khả dụng, quyền kiểm tra, phương án xuất/khôi phục và chứng nhận xóa |
| **Danh tính và bảo mật** | Toàn bộ tài khoản, xác thực và log chỉ có bên bán truy cập | Thử phân quyền quản trị, tích hợp SSO, lấy log, thu hồi quyền | Tài khoản/quyền của doanh nghiệp, quản lý danh tính, nhật ký và quy trình thu hồi |

**Điểm phụ thuộc thực chất** là hệ quả khi nhà cung cấp ngừng hỗ trợ, tăng giá, thay đổi kiến trúc hoặc quan hệ hợp tác không còn phù hợp. Cần xem từng tình huống rủi ro thay vì chỉ gắn nhãn chung “độc quyền”.

### 7.1. Phụ thuộc sản phẩm khác với phụ thuộc đối tác

- **Phụ thuộc sản phẩm:** dữ liệu nằm trong mô hình riêng, API hạn chế, chức năng đặc thù khó thay thế, đổi nền tảng cần viết lại toàn bộ quy trình.
- **Phụ thuộc đối tác triển khai:** tài liệu, cấu hình, mã tùy chỉnh, tài khoản quản trị và hiểu biết giao diện chỉ một đội nắm giữ.
- **Phụ thuộc nhà cung cấp dịch vụ vận hành:** backup, xử lý lỗi, phân quyền hoặc hạ tầng chỉ do một bên kiểm soát.

Có thể tiếp tục dùng **cùng ERP** nhưng đổi đối tác triển khai nếu quyền và tài liệu cho phép. Ngược lại, việc có nhiều đối tác chứng chỉ không giúp thoát phụ thuộc nếu dữ liệu hoặc API vẫn không thể di chuyển.

### 7.2. Các biểu hiện thường bị đánh giá thấp

**Dữ liệu chưa thực sự di chuyển được.** Một API “GetCustomers” không có nghĩa là lấy được toàn bộ hóa đơn, lịch sử sửa, chứng từ đính kèm, sổ cái và quan hệ khóa. Xuất file CSV nhưng không có mã định danh, định nghĩa đơn vị tính hoặc từ điển dữ liệu có thể làm dự án thay hệ thống rất tốn kém.

**Tùy chỉnh làm chi phí nâng cấp tăng.** Những tính năng phát triển trực tiếp vào phần lõi có thể bị ảnh hưởng khi nhà sản xuất nâng phiên bản. Cần phân biệt cấu hình chuẩn, extension được hỗ trợ và sửa mã lõi; yêu cầu ước lượng chi phí kiểm thử hồi quy.

**Quyền truy cập bị nắm giữ ngoài doanh nghiệp.** Nếu không có tài khoản quản trị thuộc doanh nghiệp, không có quyền đọc cấu hình, mapping hoặc log, đội vận hành nội bộ không thể kiểm tra sự cố mà không chờ nhà cung cấp.

**Hợp đồng không có đường lui thực thi được.** Có điều khoản “dữ liệu thuộc khách hàng” nhưng không quy định định dạng, thời gian cung cấp, mức phí, sự hỗ trợ và điều kiện xóa sau kết thúc thì quyền đó khó sử dụng trên thực tế.

## 8. Đánh giá khả năng rời hệ thống bằng kịch bản thực tế

Khả năng thoát phụ thuộc nên được kiểm chứng trước khi ký hợp đồng quan trọng, ít nhất với những thành phần có nguy cơ cao.

### Kịch bản A: đổi đối tác triển khai nhưng giữ ERP

Yêu cầu một nhóm đủ năng lực, không tham gia cấu hình ban đầu, đọc tài liệu để mô tả lại quy trình, tra lỗi tích hợp và thay đổi một quy tắc cấu hình trong môi trường thử. Ghi nhận họ cần bao lâu, thiếu quyền nào và phải hỏi nhà cung cấp cũ những thông tin gì. Việc này có thể là buổi bàn giao mô phỏng hoặc proof of transition, không cần chuyển giao production thật.

### Kịch bản B: xuất dữ liệu sang một hệ thống trung gian

Trên **dữ liệu mẫu đã được phép sử dụng**, xuất khách hàng, nhà cung cấp, mã hàng, số dư đầu kỳ, đơn còn mở, giao dịch lịch sử và chứng từ liên quan theo phạm vi đã thống nhất. Kiểm tra:

1. **Độ đầy đủ:** số bản ghi và phạm vi trường dữ liệu có đủ không?
2. **Quan hệ:** mã chứng từ, dòng chi tiết, khách hàng, kho, tài khoản, trạng thái và đơn vị tính còn liên kết đúng không?
3. **Ngữ nghĩa:** tiền tệ, thuế, đơn vị, ngày giờ, trạng thái và phương pháp định giá có được giải thích bằng từ điển dữ liệu không?
4. **Tính toàn vẹn:** tổng giá trị và số lượng đối soát được với hệ thống nguồn không?
5. **Khả năng dùng tiếp:** có thể nhập dữ liệu sang đích thử hoặc ít nhất tái dựng báo cáo cần thiết không?
6. **Điều kiện thực thi:** thời gian xuất, giới hạn số dòng, chi phí API, quyền truy cập và hỗ trợ cần thiết là bao nhiêu?

### Kịch bản C: nhà cung cấp thay đổi API hoặc ngừng hỗ trợ

Xác định thời gian báo trước ngừng API, khả năng chạy song song phiên bản, phương thức kiểm thử tương thích, mức độ kiểm soát mapping và người chịu trách nhiệm triển khai thay đổi. Tình huống này đặc biệt quan trọng với ERP tích hợp thương mại điện tử, WMS, POS, ngân hàng hoặc dịch vụ hóa đơn điện tử.

### Kịch bản D: kết thúc hợp đồng cloud

Kiểm chứng khoảng thời gian được truy cập tenant để xuất dữ liệu, quyền lấy log và bản sao lưu, hỗ trợ chuyển đổi, trách nhiệm xóa dữ liệu sau bàn giao và bằng chứng xóa khi cần. Rà soát cả việc giữ dữ liệu để đáp ứng nghĩa vụ lưu trữ của doanh nghiệp; không dựa vào lời hứa chung “luôn có thể tải dữ liệu về”.

## 9. Điều kiện đàm phán để hạn chế phụ thuộc

Các nội dung dưới đây là **đầu mục đàm phán và yêu cầu vận hành**, cần được bộ phận pháp lý, mua sắm, nghiệp vụ và CNTT rà soát theo hợp đồng thực tế:

| Nhóm điều khoản | Nội dung cần làm rõ |
|---|---|
| **Quyền đối với dữ liệu** | Khách hàng có quyền truy xuất dữ liệu nào; những loại log, tệp đính kèm, metadata và bản sao dữ liệu nào thuộc phạm vi trả về. |
| **Xuất dữ liệu và chuyển đổi** | Định dạng, từ điển dữ liệu, tần suất, thời hạn, chi phí, dịch vụ hỗ trợ xuất và kiểm thử lấy dữ liệu. |
| **Tài liệu và tài sản triển khai** | Quyền truy cập cấu hình, workflow, mapping, interface spec, custom code theo phạm vi cấp phép và runbook. |
| **API và tích hợp** | Quyền sử dụng, giới hạn, phí theo lưu lượng, thay đổi phiên bản, thời hạn thông báo, môi trường thử. |
| **Bản quyền và đơn giá** | Cách tính người dùng, giao dịch, dữ liệu, module, chi phí gia hạn, nâng cấp và phạm vi tăng giá. |
| **Mức dịch vụ và hỗ trợ** | Mức nghiêm trọng, giờ hỗ trợ, thời gian phản hồi/khắc phục, quy trình leo thang, chuyển tiếp vụ việc chưa xong. |
| **Quyền thay đối tác** | Có cho thuê đối tác khác vận hành/cấu hình không; điều kiện chứng chỉ và chuyển giao quyền truy cập. |
| **Duy trì và nâng cấp** | Lộ trình phiên bản, vòng đời hỗ trợ, tác động đến extension, trách nhiệm kiểm thử và khắc phục sau nâng cấp. |
| **Chấm dứt và bàn giao** | Quy trình exit, thời gian chuyển tiếp, đầu mối phối hợp, trách nhiệm tài chính và bảo đảm không mất truy cập dữ liệu trước khi bàn giao. |
| **Bảo mật và khôi phục** | Vai trò quản trị, yêu cầu sao lưu/khôi phục, nhật ký, quy trình xử lý sự cố, bảo vệ và xóa dữ liệu. |

Không phải mọi loại ERP đều cho phép nhận mã nguồn lõi hoặc tự quản trị hạ tầng. Mục tiêu thực tế là **bảo đảm những quyền và tài liệu đủ cho nhu cầu bảo trì, di chuyển và kiểm soát rủi ro trong mô hình sản phẩm đã chọn**. Nếu một quyền không thể có, phải định lượng hệ quả và cân nhắc biện pháp thay thế.

### Danh mục tài sản nên bàn giao trong triển khai

Ngoài hợp đồng, hãy đưa các hạng mục sau thành deliverable có tiêu chí nghiệm thu: tài liệu quy trình và fit–gap, danh sách cấu hình, quyền và ma trận vai trò, API spec và mapping, bộ dữ liệu/qui tắc migration, script ngoài lõi, bộ ca SIT/UAT, runbook xử lý sự cố, giám sát, báo cáo đối soát, hướng dẫn nâng cấp, quyết định thay đổi, sơ đồ kiến trúc và bản sao hợp lệ của cấu hình có thể phục hồi.

Đặc biệt, phải xác nhận **bàn giao tài liệu có sử dụng được**: đội nội bộ hoặc đối tác thứ hai thực hiện thử một số thao tác theo runbook, thay vì chỉ xác nhận đã nhận đủ số lượng tệp.

## 10. Ma trận chấm điểm tham chiếu và phụ thuộc

### 10.1. Tách điều kiện bắt buộc khỏi điểm ưu tiên

Trước khi chấm điểm, định nghĩa các điều kiện không thể bỏ qua: ví dụ, quyền xuất dữ liệu quan trọng, đáp ứng phân quyền tối thiểu, tích hợp bắt buộc, đối soát tài chính và khả năng vận hành trong thị trường áp dụng. Nếu một phương án không đạt điều kiện bắt buộc, **điểm trung bình cao không được tự động xóa rủi ro**.

Với các tiêu chí có thể so sánh, sử dụng thang **1–5** (1: rất yếu/không có bằng chứng đáng tin; 3: đáp ứng cơ bản có điều kiện; 5: đáp ứng tốt và bằng chứng rõ). Nên ghi riêng **độ tin cậy của bằng chứng** để tránh chấm điểm cao cho lời hứa chưa kiểm chứng.

Ví dụ trọng số giả định:

| Nhóm tiêu chí | Trọng số | Chấm điều gì? |
|---|---:|---|
| Phù hợp quy trình, dữ liệu và kiểm soát | 25% | Phù hợp hoạt động lõi và mức tùy chỉnh cần thiết |
| Tham chiếu đã được xác minh | 25% | Kết quả thực tế trong bối cảnh tương đồng và năng lực đội triển khai |
| Dữ liệu, quyền truy xuất và khả năng rời hệ thống | 20% | Mức dễ chuyển dữ liệu, bàn giao, thay dịch vụ |
| Tích hợp và khả năng nâng cấp | 15% | API, lỗi kết nối, bảo trì khi thay đổi phiên bản |
| Hỗ trợ và chi phí vòng đời | 15% | SLA, năng lực đội hỗ trợ, chi phí theo quy mô |
| **Tổng** | **100%** | **Điểm tối đa 5,00** |

**Điểm tổng = tổng của (điểm từng nhóm × trọng số tương ứng).** Bảng này là công cụ hỗ trợ quyết định, không thay thế các điều kiện bắt buộc.

### 10.2. Ví dụ so sánh hai phương án giả định

| Nhóm | Trọng số | Nhà cung cấp A | Nhà cung cấp B |
|---|---:|---:|---:|
| Phù hợp nghiệp vụ | 25% | 4,5 | 4,0 |
| Tham chiếu được xác minh | 25% | 4,2 | 3,8 |
| Dữ liệu và khả năng rời | 20% | 2,0 | 4,2 |
| Tích hợp/nâng cấp | 15% | 3,0 | 4,5 |
| Hỗ trợ và chi phí vòng đời | 15% | 4,0 | 3,6 |
| **Điểm tổng có trọng số** | **100%** | **3,63/5** | **4,01/5** |

Tính điểm A: 4,5 × 0,25 + 4,2 × 0,25 + 2,0 × 0,20 + 3,0 × 0,15 + 4,0 × 0,15 = **3,625**, làm tròn **3,63**.

Tính điểm B: 4,0 × 0,25 + 3,8 × 0,25 + 4,2 × 0,20 + 4,5 × 0,15 + 3,6 × 0,15 = **4,005**, làm tròn **4,01**.

Trong tình huống giả định này, nếu chính sách đã quy định **điểm dữ liệu và khả năng rời phải từ 3,0/5 trở lên**, A không qua điều kiện bắt buộc dù phù hợp nghiệp vụ tốt hơn. Nhóm lựa chọn phải yêu cầu A chứng minh khả năng xuất dữ liệu, thay điều khoản hợp đồng hoặc đề xuất kiểm soát chấp nhận được theo đúng thẩm quyền; không tự chọn A bằng cách tăng trọng số phù hợp nghiệp vụ vào phút cuối.

**Lưu ý độ tin cậy:** nếu điểm 4,2 cho tham chiếu A chỉ dựa trên lời kể của một khách hàng do nhà cung cấp chọn, cần ghi “bằng chứng chưa đủ” và thực hiện kiểm chứng tiếp trước quyết định. Chấm điểm không biến một thông tin yếu thành chắc chắn.

### 10.3. Đánh giá chi phí vòng đời và chi phí chuyển đổi

Không chỉ so giá bản quyền năm đầu. Khi đánh giá mức phụ thuộc, cần ước lượng:

**Tổng chi phí sở hữu (TCO) trong kỳ đánh giá** = bản quyền/thuê bao + triển khai + hạ tầng + tích hợp + làm sạch và di chuyển dữ liệu + đào tạo/thay đổi + vận hành và hỗ trợ + bảo trì/nâng cấp + các chi phí phát sinh dự kiến.

**Chi phí chuyển đổi tiềm năng** gồm: trích xuất và chuẩn hóa dữ liệu, mua/migrate sang nền tảng mới, viết lại tích hợp và tùy chỉnh, đào tạo lại, kiểm thử, vận hành song song, gián đoạn dịch vụ và hỗ trợ từ nhà cung cấp cũ. Không cộng trùng chi phí đã nằm trong TCO của cùng một kịch bản.

Khi chưa có đủ dữ liệu định lượng, dùng khoảng thấp–trung bình–cao cùng giả định rõ; không khẳng định một khoản tiết kiệm hoặc chi phí thoát hệ thống như số liệu đã chắc chắn.

## 11. Tình huống xuyên suốt: lựa chọn ERP cho doanh nghiệp phân phối

**Dữ liệu tình huống hoàn toàn giả định:** Công ty Minh Phúc có ba kho, 12.000 đơn hàng/tháng, dùng phần mềm bán hàng riêng, hệ thống kho cũ và Excel kế toán. Mục tiêu triển khai ERP là giảm đơn cần sửa do lệch tồn, rút ngắn khóa sổ và theo dõi giao dịch đầu–cuối. Doanh nghiệp đang cân nhắc hai phương án A và B.

**Nhà cung cấp A:** demo quy trình bán hàng rất tốt, cho xem ba case study; hai case ở doanh nghiệp chỉ có một kho, case thứ ba dùng phiên bản cũ. Đại diện khách hàng khen tốc độ vận hành nhưng cho biết báo cáo tùy chỉnh cần gọi chính đối tác ban đầu. API xuất dữ liệu hiện có cung cấp danh mục và đơn hàng, chưa chứng minh xuất đầy đủ lịch sử điều chỉnh tồn và tệp đính kèm. Hợp đồng đề xuất chưa mô tả thời gian hỗ trợ khi chấm dứt.

**Nhà cung cấp B:** demo ít trực quan hơn nhưng có hai tham chiếu đang vận hành hai đến bốn kho, tích hợp bán hàng ngoài ERP. Một khách hàng xác nhận dự án chậm sáu tuần vì chuẩn hóa mã hàng; sau đó vận hành ổn định và đã thay đối tác hỗ trợ với tài liệu bàn giao. Trong POC, B xuất được các bản ghi mẫu, quan hệ chi tiết và lịch sử theo danh mục đã thống nhất; tuy nhiên phí API theo dung lượng cần thương lượng.

Phân tích:

1. **Không gán lỗi lịch của B cho sản phẩm ngay:** phải xác minh việc chậm sáu tuần do dữ liệu nguồn, nguồn lực khách hàng hay năng lực đội triển khai; đồng thời xem B đã xử lý vấn đề thế nào.
2. **Tham chiếu A chưa đủ tương đồng:** cần hỏi thêm khách hàng nhiều kho/phiên bản hiện tại và kiểm thử giao dịch lỗi kết nối.
3. **Rủi ro phụ thuộc A cần bằng chứng:** thử xuất lịch sử tồn, attachment, audit log nếu cần; yêu cầu quyền bàn giao tài liệu và hỗ trợ exit trong hợp đồng.
4. **Phí API của B không thể bỏ qua:** ước lượng lưu lượng theo 12.000 đơn/tháng cộng các giao dịch điều chỉnh, kiểm tra hạn mức, khả năng tăng trưởng và mức phí khi vượt ngưỡng.
5. **Quyết định nên dựa trên điều kiện bắt buộc và toàn bộ chi phí vòng đời:** không dựa riêng vào số lượng case study, độ đẹp của demo hoặc lời hứa go-live nhanh.

### Ví dụ một phiếu kiểm chứng tham chiếu

| Trường | Giá trị minh họa |
|---|---|
| Mã và luận điểm | REF-02 – Khả năng triển khai kho đa địa điểm |
| Người tham chiếu | Trưởng vận hành tại khách hàng được phép liên hệ |
| Phạm vi của họ | Bốn kho, một hệ thống bán hàng ngoài ERP, dùng phiên bản dự kiến |
| Kết quả khai thác | Go-live chậm vì mã hàng trùng; sau khi làm sạch, đối soát tồn ổn định |
| Chứng cứ có thể chia sẻ | Mô tả kỳ đối soát và mẫu quy trình kiểm tra; không nhận dữ liệu kinh doanh nhạy cảm |
| Độ tin cậy | Trung bình–cao với quá trình triển khai; chưa xác minh hiệu năng tải cao |
| Việc cần làm | Chạy POC số lượng đơn cao, thử lỗi đồng bộ và xác nhận SLA hỗ trợ |
| Chủ xác minh | Chủ quy trình kho phối hợp kiến trúc sư tích hợp |

Phiếu này cho thấy một tham chiếu hữu ích không nhất thiết chỉ đưa ra phản hồi tích cực: **chi tiết về lỗi và cách khắc phục** thường có giá trị hơn câu trả lời “mọi việc suôn sẻ”.

## 12. Quản trị rủi ro còn lại trước khi ký hợp đồng

Đối với mỗi rủi ro phụ thuộc, lập một dòng có **xác suất, tác động, dấu hiệu kích hoạt, chủ sở hữu, biện pháp, chi phí ước tính và tình trạng**. Ví dụ:

| Mã | Rủi ro | Chỉ báo sớm | Giảm thiểu | Điều kiện quyết định |
|---|---|---|---|---|
| R-LOCK-01 | Không xuất được lịch sử giao dịch cần cho chuyển đổi | POC chỉ xuất số dư tổng | Kiểm thử export chi tiết; thỏa thuận định dạng và hỗ trợ exit | Không ký trước khi quyền và phép thử tối thiểu đạt |
| R-LOCK-02 | Chỉ một đối tác hiểu tùy chỉnh quan trọng | Không có mã nguồn/tài liệu extension thuộc phạm vi quyền hợp lệ | Bàn giao tài liệu, thử tiếp quản, đào tạo đội nội bộ | Có deliverable và tiêu chí nghiệm thu rõ |
| R-LOCK-03 | Phí API tăng mạnh khi giao dịch tăng | Bảng phí chưa nêu mức vượt ngưỡng | Mô phỏng tải và đàm phán cơ chế phí minh bạch | Có kịch bản TCO theo sản lượng tăng |
| R-REF-01 | Tham chiếu không đại diện cho dự án nhiều kho | Chỉ có ví dụ một kho | Bổ sung tham chiếu tương đồng, POC liên phòng ban | Chủ nghiệp vụ chấp nhận phần rủi ro còn lại |

Tại cuộc họp lựa chọn, người đề xuất phải trình bày **mức phù hợp, bằng chứng tham chiếu, rủi ro phụ thuộc, TCO, điều kiện hợp đồng và các giả định chưa được xác minh**. Ban chỉ đạo, mua sắm, CNTT, nghiệp vụ và pháp lý xem xét theo thẩm quyền; quyết định cần lưu lại cả lý do chọn và các cam kết phải hoàn thành trước/đầu dự án.

### Gắn vào các giai đoạn triển khai tiếp theo

- **Khảo sát fit–gap:** xác nhận từng khả năng đã được nhà cung cấp tuyên bố; chuyển ngoại lệ thành yêu cầu, thay đổi quy trình hoặc điều kiện phạm vi.
- **Thiết kế, cấu hình và tích hợp:** giữ tài liệu API/mapping, phiên bản, quyền truy cập, kiểm soát logic tùy chỉnh.
- **Migration và đối soát:** bảo đảm không mất dữ liệu bắt buộc và nguồn–đích có số liệu kiểm soát.
- **SIT/UAT:** kiểm tra lại các tình huống tham chiếu từng nêu rủi ro, nhất là lỗi tích hợp, giao dịch ngoại lệ và quyền người dùng.
- **Cutover/go-live:** khóa tiêu chí đối soát, quyền, backup, hỗ trợ và kế hoạch quay lui; không coi việc đã mua giải pháp là chứng cứ đã sẵn sàng.
- **Bàn giao vận hành:** kiểm tra runbook, hướng dẫn khôi phục, quyền quản trị, hỗ trợ thay đối tác và kế hoạch xuất dữ liệu định kỳ.

## 13. Những sai lầm cần tránh

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ gọi một khách hàng do nhà cung cấp giới thiệu | Dễ nhận bức tranh một chiều | Chọn tham chiếu tương đồng; bổ sung nguồn độc lập khi có thể. |
| Hỏi “có hài lòng không?” thay vì hỏi về giao dịch và sự cố | Ít dữ kiện kiểm chứng | Hỏi tình huống, thời điểm, tác động, cách sửa và bài học. |
| Dùng logo khách hàng làm bằng chứng khả năng ERP | Không biết phạm vi và phiên bản triển khai | Xác minh chức năng, đối tác, quy mô, phiên bản và kết quả thật. |
| Đánh đồng thành công của một khách hàng với thành công chắc chắn của mình | Bỏ qua khác biệt dữ liệu, nhân sự và quy trình | Gắn kết quả tham chiếu với rủi ro dự án, POC và yêu cầu của mình. |
| Chỉ xét phí thuê bao ban đầu | Không thấy chi phí tích hợp, nâng cấp, hỗ trợ và chuyển đổi | Lập TCO theo kịch bản và phân tích chi phí rời hệ thống. |
| Coi “có API” là đủ mở | Có thể thiếu quyền, hạn mức, dữ liệu, chiều ghi hoặc định nghĩa trường | Thử các luồng thật, export, retry, log và đối soát. |
| Hợp đồng có câu “dữ liệu là của khách hàng” nhưng không có điều kiện xuất | Khó chuyển hệ thống khi hết hợp đồng | Ràng buộc định dạng, thời hạn, chi phí, hỗ trợ và thử xuất. |
| Quá nhiều tùy chỉnh độc quyền mà không có tài liệu | Khó nâng cấp, đổi đối tác hoặc xử lý lỗi | Ưu tiên chuẩn hóa, kiểm soát extension, quy định bàn giao và thử tiếp quản. |
| Chấm điểm trung bình để che thiếu điều kiện bắt buộc | Chọn giải pháp không đủ an toàn | Tách điều kiện không thể miễn trừ khỏi tiêu chí có trọng số. |

## 14. Bài tập tự thực hành

**Tình huống giả định:** Một công ty triển khai ERP để thống nhất bán hàng, kho và kế toán. Nhà cung cấp X đưa ra ba tham chiếu: hai khách hàng cùng ngành nhưng chỉ dùng kế toán; một khách hàng dùng kho–bán hàng song không có tích hợp thương mại điện tử. X cam kết “có thể xuất tất cả dữ liệu” nhưng chỉ demo xuất danh mục khách hàng và đơn bán dạng CSV. Hợp đồng X chưa ghi rõ phí hỗ trợ chuyển đổi khi chấm dứt. Nhà cung cấp Y có tham chiếu dùng bán–kho–kế toán và API; Y báo phí API theo số giao dịch, có tài liệu và quyền truy xuất lịch sử chứng từ. Dự án dự kiến 15.000 đơn/tháng và có thể tăng gấp đôi.

**Yêu cầu:**

1. Nêu ít nhất ba câu hỏi cần hỏi khách hàng tham chiếu của X để xác định mức tương đồng với dự án.
2. Chỉ ra ba điểm phụ thuộc hoặc thiếu bằng chứng của X cần xử lý trước khi ký.
3. Thiết kế một phép thử xuất dữ liệu và một phép thử tích hợp cho cả X và Y.
4. Nêu các giả định cần có để tính chi phí API của Y khi lượng đơn tăng từ 15.000 lên 30.000 đơn/tháng.
5. Đề xuất những thông tin tối thiểu cần trình ban chỉ đạo và cách xử lý nếu một điều kiện bắt buộc chưa được xác minh.

### Gợi ý tự đối chiếu

Một lời giải đạt yêu cầu sẽ **không** coi ba tham chiếu của X là chứng cứ đủ cho tích hợp đơn bán–kho–kế toán. Cần hỏi về phiên bản ERP, giao dịch đầu–cuối, phạm vi migration, lỗi đồng bộ, thời gian vận hành ổn định, đội triển khai và lịch sử nâng cấp.

Đối với X, cần kiểm chứng **xuất được dữ liệu lịch sử/chi tiết và tệp đính kèm**, **các API và quyền truy cập thực tế**, **điều khoản exit và phí hỗ trợ**. Phép thử xuất dữ liệu lấy mẫu dữ liệu chủ, hóa đơn, dòng chứng từ, số dư, trạng thái, khóa liên kết và đối soát tổng; phép thử tích hợp gửi đơn, sửa/hủy đơn, kiểm tra giữ tồn, thử timeout và gửi lại không tạo trùng.

Với Y, phải biết số lời gọi API trên một đơn, các sự kiện khác ngoài đơn (trạng thái, kho, hoàn trả), hạn mức miễn phí, giá theo bậc, lượt retry, mức phí vượt ngưỡng và xu hướng tăng trưởng. Không thể tính chi phí chính xác chỉ từ số đơn/tháng nếu thiếu số API call và biểu phí.

Ban chỉ đạo nên nhận **ma trận phù hợp, bằng chứng/độ tin cậy của tham chiếu, POC, ma trận phụ thuộc, TCO, rủi ro còn mở, điều khoản cần đàm phán và khuyến nghị có điều kiện**. Nếu thiếu bằng chứng của một điều kiện không thể bỏ qua, phải bổ sung kiểm chứng hoặc không thông qua phương án cho đến khi đạt theo quy chế; không nâng điểm để bù.

## 15. Checklist trước khi kết luận lựa chọn

- [ ] Đã xác định tuyên bố trọng yếu cần kiểm chứng dựa trên vấn đề kinh doanh và yêu cầu ERP.
- [ ] Mỗi tham chiếu có bối cảnh, vai trò, phạm vi, phiên bản và thời gian vận hành rõ ràng.
- [ ] Có phản hồi về tình huống lỗi, migration, tích hợp, phân quyền, SIT/UAT, cutover và hỗ trợ thật.
- [ ] Đã đánh giá thiên lệch do nhà cung cấp chọn khách hàng và khác biệt giữa tham chiếu với dự án.
- [ ] Tuyên bố quan trọng đã được đối chiếu với POC, tài liệu, hợp đồng hoặc nguồn khác khi phù hợp.
- [ ] Đã thử xuất dữ liệu và đối soát; biết giới hạn API, quyền truy cập và điều kiện chuyển đổi.
- [ ] Đã phân tích phụ thuộc sản phẩm, đối tác, kiến thức vận hành, hạ tầng và chi phí hợp đồng.
- [ ] Các điều khoản bàn giao, tài liệu, hỗ trợ exit, nâng cấp, SLA và quyền thuê đối tác khác đã rõ.
- [ ] Điểm số, độ tin cậy bằng chứng và điều kiện bắt buộc được theo dõi riêng.
- [ ] Rủi ro còn lại có người chịu trách nhiệm, biện pháp, thời hạn và quyết định của cấp có thẩm quyền.

**Kết luận cần đạt:** một quyết định lựa chọn ERP có thể giải thích bằng **bằng chứng vận hành tương đồng**, đồng thời chỉ rõ **mức phụ thuộc, chi phí vòng đời và đường chuyển đổi khả thi**. Đây là nền tảng để dự án tiếp tục khảo sát fit–gap, tổ chức tích hợp, phân quyền, di chuyển dữ liệu, kiểm thử và chuyển đổi hệ thống với những giả định đã được kiểm chứng.
