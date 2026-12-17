# Chấm điểm chức năng, khả năng tích hợp và yêu cầu phi chức năng

## 1. Mục tiêu và vị trí trong quá trình lựa chọn ERP

Một hệ thống ERP có nhiều chức năng không nhất thiết là hệ thống phù hợp nhất. Sản phẩm có thể xử lý tốt mua hàng, kho và kế toán nhưng khó tích hợp với nền tảng thương mại điện tử hiện hữu; hoặc trình diễn quy trình nghiệp vụ trôi chảy nhưng không đạt yêu cầu bảo mật, hiệu năng, khôi phục sau thảm họa. Vì vậy, lựa chọn ERP phải dựa trên **tiêu chí đo được, bằng chứng kiểm chứng được và quyết định có thể truy vết**.

Bài học thuộc chương **Lựa chọn giải pháp** của **ERP_IMPLEMENTATION**. Phạm vi dịch vụ là lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; đồng thời tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Những hoạt động triển khai về sau cần được tính đến ngay khi lựa chọn giải pháp.

Sau bài này, người học có thể:

- Xây dựng bộ yêu cầu chức năng, tích hợp và phi chức năng có chủ sở hữu, mức ưu tiên và tiêu chí nghiệm thu.
- Phân biệt **điều kiện loại trừ bắt buộc** với **tiêu chí chấm điểm có trọng số**.
- Chấm điểm công bằng bằng cùng kịch bản demo, bằng chứng sản phẩm và kiểm thử chứng minh năng lực (proof of concept, PoC).
- Tính điểm tổng hợp, phát hiện rủi ro bị điểm trung bình che khuất và kiểm tra độ nhạy theo trọng số.
- Tạo biên bản khuyến nghị có căn cứ, giả định, phần chưa kiểm chứng và điều kiện trước khi ký hợp đồng hoặc chốt thiết kế triển khai.

**Phạm vi của điểm kỹ thuật:** bài tập trung vào độ phù hợp chức năng, năng lực tích hợp và yêu cầu phi chức năng (non-functional requirements, NFR). Chi phí sở hữu, ràng buộc thương mại và năng lực đối tác triển khai vẫn phải được đánh giá trong quyết định lựa chọn tổng thể, theo tiêu chí và thẩm quyền riêng; không gộp ngầm những yếu tố ấy vào điểm kỹ thuật.

## 2. Ba trụ cột đánh giá và các kiểu yêu cầu

| Trụ cột | Câu hỏi cốt lõi | Ví dụ tại dự án ERP |
|---|---|---|
| **Chức năng (Functional fit)** | ERP có hỗ trợ đúng quy trình đầu-cuối, quy tắc nghiệp vụ, kiểm soát, báo cáo và đặc thù doanh nghiệp không? | Đơn mua phải qua duyệt theo hạn mức, nhận hàng cập nhật tồn kho, hóa đơn khớp chứng từ và ghi sổ chính xác. |
| **Khả năng tích hợp (Integration fit)** | ERP trao đổi dữ liệu với hệ thống vệ tinh ổn định, an toàn, có thể giám sát và phục hồi không? | Đồng bộ đơn hàng với bán hàng trực tuyến; kết nối ngân hàng, WMS, POS, HRM hoặc nền tảng hóa đơn. |
| **Phi chức năng (NFR fit)** | ERP vận hành ở tải dự kiến với mức bảo mật, sẵn sàng, hiệu năng, phục hồi, khả năng mở rộng và khả năng quản trị cần thiết không? | Kiểm soát phân tách nhiệm vụ (SoD), SSO/MFA, thời gian phản hồi, RTO/RPO, audit log và cơ chế nâng cấp. |

Một yêu cầu hữu ích thường mô tả được **ai thực hiện, trong điều kiện nào, kết quả nào phải xảy ra, ngưỡng chấp nhận là gì và đo bằng chứng nào**. Phát biểu “giao diện dễ dùng” hoặc “API tốt” không đủ cụ thể để hai người chấm độc lập có thể đạt kết quả tương tự.

### 2.1. Phân loại yêu cầu

**Must-have / bắt buộc:** nếu không đáp ứng thì phương án không đủ điều kiện đi tiếp, trừ khi cấp có thẩm quyền chính thức sửa yêu cầu và phê duyệt hệ quả. Ví dụ: khả năng xử lý sổ sách pháp định theo phạm vi và nơi hoạt động của doanh nghiệp; kiểm soát quyền bắt buộc; khả năng xuất dữ liệu phục vụ yêu cầu kiểm toán và chuyển đổi.

**Should-have / rất quan trọng:** có thể có phương án bù nhưng phải lượng hóa chi phí, rủi ro và tác động tiến độ, chẳng hạn tính năng duyệt di động dùng cấu hình bổ sung.

**Could-have / tùy chọn:** tăng giá trị nhưng không làm mất khả năng vận hành mục tiêu nếu thiếu, chẳng hạn một loại dashboard nâng cao chưa nằm trong giai đoạn đầu.

**Out-of-scope:** chưa đánh giá/triển khai trong phạm vi lựa chọn hiện tại; phải ghi rõ để tránh cộng điểm cho tính năng không có giá trị ở dự án.

Những nhãn ưu tiên không thay cho **cơ chế gate (điều kiện qua cửa)**: có yêu cầu vừa là must-have, vừa cần đánh giá chất lượng triển khai trong phần điểm. Ví dụ, phải có cơ chế phân quyền theo vai trò để được xét tiếp; trong các sản phẩm đạt gate, mức linh hoạt, khả năng kiểm toán và công sức cấu hình vẫn có thể khác nhau và được chấm điểm.

### 2.2. Không đánh đồng tính năng với khả năng triển khai thực tế

Khi đánh giá một yêu cầu, làm rõ **cách đạt được**:

| Mức đáp ứng | Ý nghĩa thực tế | Điều cần ghi vào fit–gap |
|---|---|---|
| Standard / native | Hỗ trợ trong chức năng sẵn có, phù hợp kịch bản và phiên bản sản phẩm được đề xuất | Điều kiện cấu hình, giới hạn license và bằng chứng demo. |
| Configuration | Đạt bằng cấu hình quy tắc, workflow, tham số, báo cáo, không sửa lõi | Khối lượng cấu hình, người sở hữu, kiểm thử cần chạy. |
| Supported extension | Cần mở rộng theo cơ chế được hãng hỗ trợ | Phạm vi phát triển, bảo trì, nâng cấp, quyền sở hữu mã nguồn. |
| Integration / workaround | Cần hệ thống ngoài hoặc thao tác tạm thời để đạt kết quả | Điểm phụ thuộc, dữ liệu trung gian, vận hành ngoại lệ, kiểm soát rủi ro. |
| Major customization / unsupported | Cần can thiệp sâu, giải pháp ngoài hỗ trợ hoặc chưa chứng minh khả thi | Rủi ro kỹ thuật, hợp đồng bảo trì, dự báo chi phí và tiêu chí loại trừ. |

Một checkbox “Yes” trong RFP không cho biết sản phẩm đạt ở mức nào. Bảng đánh giá phải yêu cầu nhà cung cấp diễn giải *cách hỗ trợ* và nhóm đánh giá xác nhận bằng bằng chứng.

## 3. Chuẩn hóa danh mục yêu cầu trước khi gặp nhà cung cấp

### 3.1. Cấu trúc một dòng yêu cầu

| Trường | Mục đích |
|---|---|
| ID và phiên bản | Gắn duy nhất yêu cầu; kiểm soát thay đổi trong vòng đánh giá. |
| Luồng nghiệp vụ / hệ thống liên quan | Cho biết ảnh hưởng từ đầu đến cuối, tránh đánh giá theo màn hình rời rạc. |
| Mô tả và kịch bản | Chỉ rõ tác nhân, dữ liệu vào, thao tác, đầu ra và tình huống ngoại lệ. |
| Chủ yêu cầu / người duyệt | Xác nhận tính đúng đắn nghiệp vụ và tiêu chí chấp nhận. |
| Mức ưu tiên và gate | Phân loại bắt buộc / ưu tiên cao / tùy chọn; có phải điều kiện loại trừ không. |
| Trọng số (nếu chấm điểm) | Phản ánh mức giá trị và rủi ro đã được các bên thống nhất **trước** khi xem điểm nhà cung cấp. |
| Tiêu chí chấp nhận / phương pháp đo | Biến kỳ vọng thành kiểm thử có thể lặp lại. |
| Phương thức kiểm chứng | Tài liệu sản phẩm, scripted demo, PoC, benchmark hoặc xác nhận bằng hợp đồng/SLA. |
| Kết quả từng ứng viên | Điểm số, mức phù hợp, tài liệu chứng cứ, khoảng trống, người chấm, trạng thái xác minh. |

Ví dụ ba yêu cầu đã chuẩn hóa:

| ID | Loại | Yêu cầu và tiêu chí chấp nhận minh họa |
|---|---|---|
| F-017 | Chức năng, must-have | Quy trình mua hàng phải chặn một người vừa tạo vừa tự duyệt đơn vượt hạn mức, kể cả khi thay đổi vai trò; xác minh qua thử nghiệm với ít nhất ba tài khoản được phân quyền khác nhau. |
| I-009 | Tích hợp, ưu tiên cao | Nhận đơn từ hệ thống bán hàng bằng API/queue; khi gửi trùng mã giao dịch, ERP không tạo đơn trùng; khi mất kết nối, có hàng đợi xử lý lại và cảnh báo cho người vận hành. |
| N-006 | NFR, gate minh họa | Với 200 người dùng đồng thời, 95% yêu cầu tra cứu đơn hàng trả lời trong không quá 3 giây, trên bộ dữ liệu và cấu hình tương đương tải đã thống nhất. |

Các con số trong bảng chỉ nhằm minh họa **cách đặc tả**. Ngưỡng thật phải do chủ nghiệp vụ, kiến trúc, vận hành, bảo mật và nhà tài trợ phê duyệt theo nhu cầu, quy định và chi phí chấp nhận của tổ chức.

### 3.2. Tránh sai ngay từ khâu xây dựng danh mục

- Khảo sát **quy trình hiện tại (as-is)** và quy trình đích dự kiến (**to-be**), không sao chép máy móc mọi thao tác cũ thành yêu cầu tùy biến.
- Dùng luồng đầu-cuối như procure-to-pay (mua đến thanh toán), order-to-cash (đơn hàng đến thu tiền), record-to-report (ghi nhận đến báo cáo), thay vì chỉ liệt kê từng menu.
- Ghi ngoại lệ nghiệp vụ: trả hàng, hủy phiếu, điều chỉnh giá, giao hàng một phần, chứng từ sai, khóa sổ, hoàn tiền và xử lý đa công ty nếu áp dụng.
- Làm rõ kỳ triển khai: chức năng cần **tại go-live** khác với ý tưởng ở giai đoạn sau. Không cộng điểm cho tương lai thiếu cam kết thực thi.
- Đóng băng phiên bản yêu cầu cho một vòng chấm; mọi thay đổi cần được duyệt và thông báo **đồng đều** đến các nhà cung cấp.

## 4. Chấm điểm chức năng theo kịch bản nghiệp vụ

### 4.1. Nhóm năng lực cần khảo sát

| Nhóm | Kịch bản tiêu biểu | Bằng chứng ưu tiên |
|---|---|---|
| Tài chính và kế toán | Định khoản, công nợ, tài sản, quản lý kỳ, hợp nhất hoặc đa tiền tệ khi có nhu cầu | Chứng từ, bút toán, số dư, quy trình khóa sổ, nhật ký phê duyệt. |
| Mua hàng và nhà cung cấp | Đề nghị mua, hạn mức duyệt, đơn mua, nhận hàng, đối chiếu hóa đơn, thanh toán | Kịch bản xuyên suốt với dữ liệu thực tế đã ẩn danh, kiểm tra SoD. |
| Bán hàng và phân phối | Báo giá, đơn, hạn mức tín dụng, giao nhận, lập hóa đơn, trả hàng | Dòng chứng từ và tồn kho–công nợ thay đổi theo từng bước. |
| Kho và chuỗi cung ứng | Tồn khả dụng, lô/serial, chuyển kho, kiểm kê, giá vốn, hoạch định bổ sung | Đối soát số lượng và giá trị ở nhiều địa điểm. |
| Sản xuất / dự án / dịch vụ (nếu nằm trong phạm vi) | Định mức, lệnh sản xuất, dự toán, ghi nhận chi phí, lịch và năng lực | Chạy kịch bản chuẩn và ngoại lệ thuộc ngành. |
| Báo cáo và kiểm soát | Báo cáo quản trị, vết kiểm toán, luồng phê duyệt, phân quyền theo dữ liệu | Kết quả truy vấn, nguồn dữ liệu, lịch sử thay đổi và quyền xem. |
| Địa phương hóa / đặc thù ngành | Thuế, chứng từ điện tử, biểu mẫu, quy định ngôn ngữ và báo cáo | Bằng chứng phù hợp phạm vi địa lý và phiên bản cung cấp; xác nhận từ chuyên gia phụ trách. |

Không phải doanh nghiệp nào cũng cần toàn bộ nhóm. Nhóm không áp dụng phải được loại khỏi danh mục **trước** chấm điểm, và trọng số phải được chuẩn hóa lại có phê duyệt.

### 4.2. Thiết kế scripted demo công bằng

Nhóm đánh giá chuẩn bị **một kịch bản và một bộ dữ liệu chuẩn** cho mọi ứng viên. Ví dụ với procure-to-pay:

1. Người yêu cầu tạo đề nghị mua vật tư, hệ thống kiểm tra ngân sách.
2. Người duyệt phù hợp hạn mức chấp thuận; người tạo thử tự phê duyệt phải bị từ chối theo chính sách.
3. Chuyển thành đơn mua, nhận một phần hàng và ghi nhận tồn kho.
4. Nhận hóa đơn có chênh lệch số lượng hoặc giá; hệ thống phản ứng theo quy tắc đối chiếu đã định.
5. Hoàn thành duyệt công nợ, ghi bút toán; xem báo cáo và vết kiểm toán.
6. Thực hiện một tình huống hủy/sửa để kiểm tra kiểm soát và khả năng khôi phục trạng thái.

Yêu cầu nhà cung cấp chạy demo **trên sản phẩm và phiên bản họ chào bán**, ghi rõ tính năng nào là chuẩn, tính năng nào có cấu hình trước, tính năng nào phụ thuộc phần mở rộng. Nhóm nghiệp vụ tự kiểm tra chứng từ đầu ra; nhóm kỹ thuật ghi nhận log và phụ thuộc. Hạn chế chấm theo vẻ đẹp của slide hoặc màn hình riêng lẻ.

### 4.3. Cách đánh giá khoảng trống chức năng

Đối với mọi điểm chưa đạt, ghi **fit–gap** gồm: ID yêu cầu, hiện trạng sản phẩm, cách xử lý đề xuất, mức can thiệp, tác động tiến độ–chi phí–kiểm thử–nâng cấp, người chịu trách nhiệm, rủi ro còn lại và quyết định chấp nhận. Giải pháp thay thế bằng phát triển riêng chưa được chứng minh phải có kế hoạch PoC và điều khoản cung cấp cụ thể; không coi lời hứa “customize được” ngang bằng chức năng đã chạy.

## 5. Chấm điểm khả năng tích hợp

ERP hiếm khi vận hành đơn độc. Hệ sinh thái hiện hữu có thể gồm CRM, POS, WMS, MES, HRM, ngân hàng, cổng thuế hoặc hệ thống dữ liệu phân tích. Khả năng tích hợp không chỉ là có API: cần xem **hợp đồng dữ liệu, độ tin cậy, bảo mật, hiệu năng và khả năng vận hành sau go-live**.

### 5.1. Lập bản đồ tích hợp trước khi chấm

Mỗi kết nối nên có ít nhất:

| Trường | Ví dụ |
|---|---|
| ID và hai đầu hệ thống | INT-04: nền tảng bán hàng → ERP |
| Đối tượng dữ liệu và chủ dữ liệu | Đơn hàng, khách hàng, trạng thái thanh toán; hệ thống gốc (system of record) được xác nhận |
| Hướng và thời điểm đồng bộ | Một chiều/hai chiều; sự kiện, theo lô hoặc theo yêu cầu; độ trễ cho phép |
| Lưu lượng và kích thước | Đơn hàng/ngày, đỉnh giao dịch/giờ, số dòng/chứng từ, payload tối đa |
| Ràng buộc nhất quán | Quy tắc chống trùng, thứ tự sự kiện, transaction boundary, đối soát khi chênh lệch |
| Bảo mật | Phương thức xác thực, phân quyền dịch vụ, quản lý bí mật, mã hóa và audit |
| Khả năng vận hành | Giám sát, retry, cảnh báo, hàng đợi lỗi, reprocess, người chịu trách nhiệm |
| Kiểm chứng | Tài liệu API, sandbox, log kiểm thử, benchmark, hợp đồng hỗ trợ |

### 5.2. Bộ tiêu chí tích hợp thường dùng

| Tiêu chí | Câu hỏi chấm | Kiểm chứng |
|---|---|---|
| Giao diện và tài liệu | Có API/connector được hỗ trợ, phiên bản hóa, cơ chế phân trang, giới hạn tốc độ và tài liệu thay đổi không? | Đọc đặc tả, gọi API thật trong sandbox. |
| Bảo mật kết nối | Hỗ trợ xác thực máy–máy, quyền tối thiểu, xoay vòng bí mật, mã hóa trên đường truyền và ghi nhận truy cập không? | Kiểm tra cấu hình và quyền thực tế. |
| Độ tin cậy | Khi timeout, kết nối chập chờn hay nhận cùng event hai lần, có cơ chế chống trùng, retry an toàn, xử lý lỗi và đối soát không? | Tiêm lỗi, phát lại thông điệp, so sánh trước–sau. |
| Mô hình dữ liệu | Có mã định danh ổn định, mapping rõ ràng, kiểm tra tính hợp lệ và cơ chế cập nhật một phần không? | Thực hiện bộ dữ liệu mẫu có ngoại lệ. |
| Khả năng xuất và di chuyển | Trích xuất được dữ liệu và lịch sử cần thiết với định dạng, metadata và khối lượng phù hợp không? | Export thực tế, thử làm sạch–nạp–đối soát. |
| Theo dõi vận hành | Có correlation ID, log truy vết, dashboard, cảnh báo, công cụ reprocess và phân quyền vận hành không? | Diễn tập lỗi, xác định lỗi thuộc hệ thống nào. |
| Thay đổi và nâng cấp | Khi nâng phiên bản ERP, API/connector có cam kết tương thích, cơ chế thông báo deprecation và môi trường thử nghiệm không? | Xem chính sách phiên bản và thử một trường hợp thay đổi. |

**Lưu ý về tính nhất quán:** một HTTP 200 chỉ nói API đã nhận hoặc xử lý theo cách nó định nghĩa; không đủ chứng minh đơn hàng đã được ghi đúng một lần vào sổ nghiệp vụ. Cần đối chiếu trạng thái nguồn và đích, xử lý sự kiện đến muộn, lặp và mất thứ tự. Nhiều hệ thống dùng mô hình *at-least-once delivery*, vì vậy yêu cầu nghiệp vụ “không tạo trùng” thường cần khóa idempotency hoặc quy tắc phát hiện trùng.

### 5.3. Kịch bản PoC tích hợp tiêu biểu

Đặt điều kiện minh họa: đồng bộ 5.000 đơn/giờ từ kênh bán hàng, dữ liệu có địa chỉ giao hàng, dòng khuyến mãi và thuế; yêu cầu mỗi đơn hợp lệ được tạo **một** lần trong ERP. Bộ kiểm thử gồm:

- Gửi một đơn hợp lệ và kiểm tra ID liên hệ giữa hai hệ thống, tổng giá trị, thuế, tồn kho, trạng thái.
- Gửi lại cùng mã nghiệp vụ nhiều lần; xác nhận **không tạo bản ghi trùng**.
- Mô phỏng mất kết nối 15 phút; xác nhận cơ chế lưu tạm, phát lại có kiểm soát và đo độ trễ phục hồi.
- Gửi bản ghi thiếu mã hàng hoặc sai cấu trúc; xác nhận hàng đợi lỗi, cảnh báo và quy trình sửa–nạp lại.
- Thay đổi trạng thái ở hệ thống gốc, rồi đối soát số lượng đơn/giá trị và nhật ký sau khi chạy tải.
- Đo số bản ghi thất bại, độ trễ p95, mức tiêu thụ tài nguyên, giới hạn tốc độ và công sức vận hành.

**Ngưỡng chấp nhận và quy mô ở đây là ví dụ**, cần chốt theo tải dự báo, SLA nghiệp vụ và kiến trúc thực tế trước khi dùng làm phép thử loại trừ. PoC phải ghi phiên bản ERP, connector, cấu hình, dữ liệu và môi trường để biết kết quả có đại diện cho hệ thống sẽ triển khai hay không.

## 6. Chấm điểm yêu cầu phi chức năng (NFR)

NFR mô tả hệ thống phải vận hành **tốt đến đâu và trong điều kiện nào**. Nên định nghĩa mục tiêu bằng chỉ số, khối lượng, cách đo, khoảng thời gian và trách nhiệm vận hành, thay cho khẩu hiệu “nhanh, bảo mật, mở rộng dễ dàng”.

| Nhóm | Ví dụ tiêu chí đo được | Cách xác minh và câu hỏi giới hạn |
|---|---|---|
| Hiệu năng | 95% thao tác truy vấn đơn hàng trả lời trong ≤ 3 giây ở mức 200 người dùng đồng thời, với bộ dữ liệu đã thống nhất | Benchmark theo giao dịch, tải thực tế, thời gian chạy đủ dài; xác định có tính thời gian mạng/người dùng hay không. |
| Khả năng mở rộng | Hoàn tất 20.000 dòng đơn mỗi giờ ở tải đỉnh, với phương án nâng công suất và chi phí rõ | Thử tải theo kịch bản tăng trưởng, đánh giá giới hạn API, batch và DB. |
| Sẵn sàng | Mục tiêu sẵn sàng dịch vụ và lịch bảo trì được ghi trong SLA, bao gồm định nghĩa thời gian gián đoạn | Đối chiếu hợp đồng, lịch bảo trì, dữ liệu vận hành có căn cứ. |
| Khôi phục sau sự cố | RTO tối đa 4 giờ và RPO tối đa 15 phút **nếu** đó là ngưỡng dự án đã thống nhất | Kiểm tra kiến trúc sao lưu, diễn tập failover/restore; phân biệt khôi phục dữ liệu và phục hồi tích hợp. |
| Bảo mật và phân quyền | SSO/MFA theo chính sách, RBAC, SoD, tài khoản đặc quyền, mã hóa và quản lý khóa | Dùng tài khoản kiểm thử, rà quyền theo chức năng và tổ chức, thử cấp/thu hồi quyền. |
| Kiểm toán và tuân thủ | Lưu vết ai sửa chứng từ, trước–sau, thời điểm, lý do; thời hạn lưu phù hợp nghĩa vụ áp dụng | Thử sửa và truy xuất log; xem chính sách lưu trữ, khả năng xuất dữ liệu. |
| Khả năng vận hành | Có monitoring, log, cảnh báo, runbook, phân tách môi trường, hỗ trợ xử lý sự cố và lịch nâng cấp | Diễn tập ca lỗi, xem dashboard và SLA hỗ trợ. |
| Khả năng dùng và tiếp cận | Các nhóm người dùng hoàn tất tác vụ với mức lỗi và thời gian mục tiêu; đáp ứng yêu cầu tiếp cận được tổ chức xác định | Usability test với người dùng thực, thiết bị và ngôn ngữ mục tiêu. |
| Di trú và khả năng rời nền tảng | Xuất đủ master data, số dư, giao dịch/hồ sơ lịch sử theo phạm vi đã định, đúng cấu trúc và thời hạn | Chạy thử export, đối chiếu số lượng/giá trị, đánh giá phụ thuộc nhà cung cấp. |

**RTO (Recovery Time Objective)** là thời gian gián đoạn tối đa mục tiêu cho phép khi phục hồi dịch vụ. **RPO (Recovery Point Objective)** là mức mất dữ liệu theo thời gian tối đa mục tiêu cho phép. RTO 4 giờ và RPO 15 phút không đồng nghĩa nhà cung cấp đã chứng minh được điều đó: cần bằng chứng thử phục hồi, điều kiện áp dụng và cam kết phù hợp.

### 6.1. Biến NFR mơ hồ thành bài kiểm tra

Yêu cầu mơ hồ: “ERP chịu tải lớn khi chốt kỳ.”

Phiên bản có thể kiểm thử: “Trong kỳ chốt sổ, hệ thống phục vụ 200 người dùng đồng thời, chạy job kết chuyển 2 triệu dòng bút toán trong cửa sổ 90 phút; không mất hoặc lặp bút toán; 95% truy vấn sổ cái thông thường trả lời trong không quá 5 giây. Bộ dữ liệu, cấu hình, phần cứng và cách đo được ghi vào kế hoạch benchmark.”

Yêu cầu mơ hồ: “Hệ thống an toàn.”

Phiên bản có thể kiểm thử: “Tài khoản nhân viên bán hàng không thể xem dữ liệu lương và không thể cấp quyền quản trị; hoạt động thay đổi quyền phải ghi nhật ký có thể truy vấn. Nhóm quản trị nhận cảnh báo khi cấp quyền đặc biệt. Việc miễn trừ tuân theo thẩm quyền phê duyệt.”

Hai mô tả trên là **mẫu kỹ thuật**, không tự động là yêu cầu của mọi dự án. Mức tải, chính sách truy cập và nghĩa vụ pháp lý phải xuất phát từ khảo sát doanh nghiệp.

### 6.2. Lưu ý với SaaS và giải pháp cài đặt tại chỗ

Với **SaaS**, đánh giá khu vực lưu dữ liệu, khả năng truy xuất/di trú, quyền quản trị tenant, lịch bảo trì, phụ thuộc internet, điều khoản SLA, khả năng quan sát và ranh giới trách nhiệm chia sẻ. Với **on-premises hoặc tự quản lý**, đánh giá kiến trúc HA/DR, năng lực đội vận hành, bản vá bảo mật, tài nguyên lưu trữ, sao lưu và giám sát. Không mặc định SaaS luôn an toàn/sẵn sàng hơn hoặc on-premises luôn dễ tích hợp hơn: kiểm chứng theo kiến trúc và hợp đồng cụ thể.

## 7. Tổ chức chấm điểm có thể lặp lại

### 7.1. Giai đoạn đánh giá

1. **Chốt phạm vi và tiêu chí.** Chủ quy trình, kiến trúc sư tích hợp, an toàn thông tin, dữ liệu, vận hành, PM và mua sắm thống nhất danh mục, trọng số, cách loại trừ và nguồn bằng chứng.
2. **Kiểm tra điều kiện bắt buộc.** Đánh giá gate tối thiểu; phân biệt **đạt**, **không đạt**, **chưa đủ bằng chứng**. “Chưa đủ bằng chứng” cần kiểm chứng bổ sung trước khi xác nhận đủ điều kiện; không mặc nhiên coi là đạt.
3. **Chuẩn hóa bằng chứng.** Gửi cùng yêu cầu, script demo, tình huống lỗi, dữ liệu, thời lượng và câu hỏi cho tất cả ứng viên. Lưu phiên bản sản phẩm, cấu hình, ngày đánh giá.
4. **Chấm độc lập.** Nghiệp vụ đánh giá chức năng, kỹ thuật đánh giá tích hợp, nhóm bảo mật/vận hành đánh giá NFR; mỗi điểm có ghi chú và dẫn chứng.
5. **Hiệu chỉnh và tổng hợp.** Thảo luận bất đồng bằng bằng chứng, ghi nhận lý do điều chỉnh, tính điểm theo trọng số đã duyệt.
6. **PoC cho rủi ro trọng yếu.** Kiểm thử các điểm có độ bất định hoặc ảnh hưởng go-live lớn; cập nhật đánh giá khi có dữ liệu thực.
7. **Phân tích độ nhạy và khuyến nghị.** Xem mức ổn định của thứ hạng, rủi ro còn mở và điều kiện triển khai; trình hội đồng có thẩm quyền ra quyết định.

### 7.2. Cơ chế gate trước khi xếp hạng

Ví dụ danh sách **gate chỉ mang tính minh họa**:

| Gate | Cách xác minh | Kết quả |
|---|---|---|
| G-01: đáp ứng yêu cầu nghiệp vụ/pháp định thiết yếu đã phê duyệt | Kịch bản kế toán, báo cáo và kiểm chứng nghiệp vụ | Pass / Fail / Pending |
| G-02: ngăn được xung đột phân quyền không được phép trong phạm vi áp dụng | Thử theo vai trò và ma trận SoD | Pass / Fail / Pending |
| G-03: tích hợp được với kết nối trên đường găng | PoC khả thi và tài liệu bảo đảm hỗ trợ | Pass / Fail / Pending |
| G-04: đủ khả năng xuất dữ liệu để chuyển đổi, đối soát và chuyển giao | Chạy export mẫu, kiểm tra dữ liệu đầy đủ | Pass / Fail / Pending |
| G-05: đạt yêu cầu khôi phục/tuân thủ bắt buộc | Báo cáo thử phục hồi, hợp đồng, bằng chứng phù hợp | Pass / Fail / Pending |

Các gate phải được ký duyệt **trước khi nhận điểm** và gắn với mức rủi ro kinh doanh. Chỉ những phương án đạt đủ các gate bắt buộc mới được đưa vào bảng xếp hạng hợp lệ; trường hợp Pending phải ghi là chưa đủ điều kiện kết luận. Có thể xin phê duyệt điều chỉnh yêu cầu theo quy trình thay đổi, nhưng không tự đổi trạng thái Fail thành Pass để đạt thứ hạng cao.

### 7.3. Thang điểm 0–5 có neo đánh giá

| Điểm | Ý nghĩa | Bằng chứng điển hình |
|---:|---|---|
| **0** | Không có khả năng đáp ứng, hoặc đã chứng minh không đáp ứng yêu cầu | Kiểm thử thất bại và không có phương án phù hợp. |
| **1** | Khoảng trống rất lớn; cần thiết kế lại sâu, phụ thuộc cách làm chưa được hỗ trợ | Kiến trúc/phương án chưa khả thi hoặc công sức không tương xứng. |
| **2** | Chỉ đáp ứng một phần; cần nhiều tùy biến, kết nối bổ sung hoặc xử lý thủ công, rủi ro cao | Demo/PoC xác nhận một phần, còn nhiều điểm mở. |
| **3** | Đáp ứng nhu cầu chính qua cấu hình/mở rộng hoặc phương án bù chấp nhận được, có hạn chế | Kịch bản chính đạt; ngoại lệ hoặc vận hành cần kiểm soát thêm. |
| **4** | Đáp ứng tốt bằng cấu hình tiêu chuẩn, còn khoảng trống nhỏ và kế hoạch xử lý rõ | Script demo/PoC đạt gần hết, bằng chứng nhất quán. |
| **5** | Đáp ứng đầy đủ phạm vi và ngoại lệ ưu tiên bằng cơ chế hỗ trợ chính thức, đã chứng minh ở điều kiện đại diện | PoC có dữ liệu và kết quả đối chiếu, không còn gap trọng yếu trong tiêu chí đó. |

Các mô tả là khung chung. Đối với tiêu chí hiệu năng, độ trễ và RTO/RPO cần **rubric riêng theo ngưỡng**; không dùng điểm 3 để hợp thức hóa việc **không đạt gate**. Người chấm cần phân biệt:

- **Điểm năng lực**: thực tế đáp ứng đến mức nào.
- **Trạng thái bằng chứng**: đã kiểm chứng/chưa kiểm chứng/không còn phù hợp phiên bản.
- **Rủi ro còn lại**: xác suất, tác động, biện pháp và chủ xử lý.

Một lời khẳng định trong hồ sơ marketing chỉ là **claim**; không nên tự động cho điểm 4–5. Nếu chưa thể xác nhận thì đánh dấu Pending và lên lịch kiểm chứng, tránh dùng điểm số làm giả cảm giác chắc chắn.

### 7.4. Quy tắc đồng thuận và chống thiên lệch

Mỗi yêu cầu nên có ít nhất người đánh giá đúng chuyên môn và người đối chiếu khác. Khi khác nhau từ 2 điểm trở lên, xem lại script, log và định nghĩa rubric trước khi chốt; không chỉ lấy trung bình để “hòa giải”. Ghi lại ý kiến chưa thống nhất và người có thẩm quyền chốt. Thành viên có xung đột lợi ích phải công bố; các ứng viên được cùng cơ hội làm rõ điều kiện đánh giá.

## 8. Xây trọng số và tính điểm tổng hợp

### 8.1. Ví dụ một cơ cấu trọng số kỹ thuật

Một doanh nghiệp giả định ưu tiên quy trình cốt lõi nhưng vẫn có nhiều hệ thống vệ tinh. Hội đồng thống nhất **chức năng 50%, tích hợp 25%, NFR 25%** trước khi xem bài demo:

| ID | Tiêu chí | Trọng số (%) | Người xác nhận bằng chứng |
|---|---|---:|---|
| F-01 | Procure-to-pay và kiểm soát duyệt mua | 20 | Chủ mua hàng và tài chính |
| F-02 | Order-to-cash, bán hàng và kho | 15 | Chủ bán hàng/kho |
| F-03 | Record-to-report, đóng kỳ và đối soát | 10 | Chủ kế toán |
| F-04 | Báo cáo quản trị, đặc thù áp dụng | 5 | Chủ dữ liệu/nghiệp vụ |
| I-01 | API, connector, xác thực và tài liệu | 9 | Kiến trúc sư tích hợp |
| I-02 | Độ tin cậy, retry, chống trùng, nhất quán | 7 | Kiến trúc sư tích hợp và QA |
| I-03 | Export, mapping và khả năng di trú dữ liệu | 5 | Trưởng dữ liệu |
| I-04 | Logging, alerting và reprocess | 4 | Nhóm vận hành tích hợp |
| N-01 | Bảo mật, phân quyền, SoD, audit | 9 | Bảo mật và kiểm soát nội bộ |
| N-02 | Hiệu năng và khả năng mở rộng | 6 | Hiệu năng/kiến trúc |
| N-03 | Sẵn sàng, backup, RTO/RPO | 6 | Vận hành và DR |
| N-04 | Vận hành, hỗ trợ và nâng cấp | 4 | Vận hành và PM |
| **Tổng** | | **100** | |

Đây là **ví dụ mô hình**, không phải trọng số chuẩn cho tất cả dự án. Một tổ chức cần xử lý số lượng giao dịch khổng lồ hoặc nhiều điểm tích hợp có thể tăng trọng số tích hợp; dự án chịu nghĩa vụ bảo mật đặc biệt có thể tăng NFR hoặc bổ sung gate kiểm soát. Phê duyệt trọng số bằng căn cứ ưu tiên nghiệp vụ, rủi ro và giai đoạn triển khai.

### 8.2. Công thức

Với thang điểm 0–5 và các trọng số \(w_i\) tính bằng phần trăm, tổng \(\sum_i w_i=100\):

\[
\text{Điểm kỹ thuật (0–100)} = \sum_{i=1}^{n} w_i \times \frac{s_i}{5}
\]

Trong đó \(s_i\) là điểm tiêu chí \(i\). Để tính điểm trung bình của một nhóm (thang 0–5), dùng:

\[
\bar{s}_{\text{nhóm}}=\frac{\sum_{i\in\text{nhóm}}w_i s_i}{\sum_{i\in\text{nhóm}}w_i}
\]

Không cộng điểm thô các nhóm nếu trọng số khác nhau. Nếu tiêu chí **không áp dụng** hoặc có dữ liệu thiếu, phải phân loại và phê duyệt cách xử lý; không tự động gán 0, 5 hoặc chia lại trọng số sau khi xem nhà cung cấp nào có lợi. Điểm “chưa kiểm chứng” không được dùng như điểm chính thức cho quyết định cuối.

### 8.3. Ví dụ tính điểm ba giải pháp

Giả định ba ứng viên A, B, C đã **Pass mọi gate** và điểm từng nhóm được tổng hợp từ các tiêu chí chi tiết đã duyệt:

| Nhóm | Trọng số | A (0–5) | B (0–5) | C (0–5) |
|---|---:|---:|---:|---:|
| Chức năng | 50% | 4,3 | 3,9 | 4,6 |
| Tích hợp | 25% | 3,2 | 4,4 | 2,4 |
| NFR | 25% | 3,5 | 4,2 | 3,8 |

Tính điểm kỹ thuật:

- **A:** \(50\times4{,}3/5+25\times3{,}2/5+25\times3{,}5/5=43+16+17{,}5=76{,}5\).
- **B:** \(50\times3{,}9/5+25\times4{,}4/5+25\times4{,}2/5=39+22+21=82{,}0\).
- **C:** \(50\times4{,}6/5+25\times2{,}4/5+25\times3{,}8/5=46+12+19=77{,}0\).

**Với bộ trọng số đã duyệt, B dẫn đầu về điểm kỹ thuật (82,0/100)**. C có chức năng tốt nhất nhưng tích hợp yếu; dù đã đạt mức tối thiểu để qua gate, các rủi ro tùy biến, vận hành interface và phụ thuộc go-live vẫn cần được trình bày. Kết luận này chưa tự động là quyết định mua B vì cần đánh giá điều kiện thương mại, TCO, năng lực đối tác và các điều khoản hợp đồng.

### 8.4. Phân tích độ nhạy để tránh kết luận mong manh

Kiểm tra kịch bản *giả định* nếu chức năng được ưu tiên 70%, tích hợp 15%, NFR 15%:

| Ứng viên | Tính theo 70/15/15 | Điểm / 100 |
|---|---|---:|
| A | \(70\times4{,}3/5+15\times3{,}2/5+15\times3{,}5/5\) | **80,3** |
| B | \(70\times3{,}9/5+15\times4{,}4/5+15\times4{,}2/5\) | **80,4** |
| C | \(70\times4{,}6/5+15\times2{,}4/5+15\times3{,}8/5\) | **83,0** |

Thứ hạng chuyển sang **C**. Điều đó cho thấy khuyến nghị nhạy với cách tổ chức ưu tiên ba trụ cột. Phân tích độ nhạy **không phải lý do để thay trọng số đã duyệt sau khi nhìn điểm**; nó là công cụ giúp hội đồng hiểu đánh đổi và kiểm tra xem giả định ưu tiên ban đầu có phản ánh mục tiêu kinh doanh không. Nếu thay đổi phạm vi/ưu tiên thực sự, phải chốt phiên bản tiêu chí mới và áp dụng lại công bằng cho tất cả ứng viên.

### 8.5. Tránh cộng điểm cao để che điều kiện bắt buộc

Giả sử một ứng viên có điểm tổng 91/100 nhưng trong kiểm thử chỉ đáp ứng **RPO 24 giờ**, trong khi yêu cầu RPO tối đa **1 giờ** là gate bắt buộc đã phê duyệt. Ứng viên **Fail gate**, nên không được coi là đủ điều kiện chỉ vì 91 điểm. Đội lựa chọn phải yêu cầu phương án khắc phục đã được kiểm chứng hoặc trình cấp có thẩm quyền phê duyệt điều chỉnh yêu cầu sau khi phân tích hậu quả; không tự ý sửa điểm NFR để “bù”.

## 9. Kiểm chứng bằng PoC và quản lý bằng chứng

### 9.1. Chọn đúng mục tiêu PoC

Không cần PoC mọi tính năng. Ưu tiên nội dung **rủi ro cao, khác biệt lớn giữa các ứng viên hoặc có khả năng chặn go-live**, đặc biệt:

- Kịch bản end-to-end mà các luồng nghiệp vụ có nhiều ngoại lệ và SoD.
- Tích hợp với ứng dụng trọng yếu, ngữ nghĩa giao dịch phức tạp, thiếu connector chuẩn.
- Chuyển đổi dữ liệu nhiều lịch sử và yêu cầu đối soát số dư, giá trị, số lượng.
- Hiệu năng tại tải đỉnh, độ trễ API, sao lưu và khôi phục.
- Quyền theo công ty/chi nhánh/dòng dữ liệu; thao tác người dùng đặc quyền và khả năng audit.

PoC phải có **đề bài – dữ liệu – điều kiện thử – người quan sát – tiêu chí Pass/Fail – log kết quả – quyết định**. Phạm vi PoC, phiên bản sản phẩm, môi trường, cấu hình và sự hỗ trợ của nhà cung cấp phải được ghi; nếu dùng môi trường demo tối ưu bất thường hoặc dữ liệu quá nhỏ, không suy kết quả đó thành cam kết sản xuất.

### 9.2. Mẫu biên bản kiểm chứng

| Trường | Ví dụ |
|---|---|
| Yêu cầu / bài thử | I-009 / TEST-I-009-03: gửi lại giao dịch trùng |
| Môi trường | Sandbox ERP phiên bản X.Y, connector phiên bản Z, cấu hình kiểm thử đã chốt |
| Dữ liệu | 100 mã đơn độc lập, mỗi mã được gửi lặp 3 lần |
| Kỳ vọng | 100 đơn được tạo, không có đơn trùng; đủ trace ID, trạng thái lỗi minh bạch |
| Kết quả | 100 đơn, 0 trùng; có file đối soát, log và cảnh báo |
| Đánh giá | Pass đối với testcase này; chưa chứng minh tải đỉnh 5.000 đơn/giờ |
| Owner / ngày | Kiến trúc sư tích hợp và QA xác nhận, ngày kiểm thử |
| Rủi ro còn lại | Cần thử failover và chạy tải trên môi trường đại diện |

Kết quả một testcase không chứng minh mọi yêu cầu liên quan đều đạt; mỗi tuyên bố phải được nối với đúng phạm vi thử và bằng chứng. Lưu trữ chứng cứ có phân quyền vì có thể chứa cấu hình, dữ liệu mẫu nhạy cảm và thông tin kiến trúc.

## 10. Tổng hợp fit–gap, rủi ro và quyết định chọn giải pháp

Không dừng ở bảng điểm. Mỗi nhà cung cấp nên có **bảng khoảng trống còn lại** và cách xử lý từ lựa chọn đến triển khai:

| Nội dung cần lưu | Ví dụ |
|---|---|
| Gap và loại xử lý | F-017 cần cấu hình quy tắc duyệt; I-009 cần bổ sung lớp chống trùng |
| Cách chứng minh khả thi | Demo lại, PoC, kiến trúc tích hợp được duyệt, biên bản kiểm thử |
| Tác động nguồn lực và lịch | 2 sprint phát triển bổ sung, phụ thuộc sandbox hệ thống vệ tinh |
| Tác động vận hành | Giám sát hàng đợi, thủ tục khôi phục, trách nhiệm sửa mapping |
| Tác động nâng cấp và hỗ trợ | Extension được hỗ trợ bởi nhà cung cấp nào, điều khoản tương thích phiên bản |
| Chủ rủi ro / mức độ chấp nhận | Kiến trúc sư tích hợp chịu trách nhiệm; lãnh đạo có thẩm quyền xem rủi ro còn lại |
| Điều kiện đưa vào hợp đồng / kế hoạch | Phạm vi deliverable, nghiệm thu, thời hạn, SLA, trách nhiệm hai phía |

**Nhà cung cấp đạt điểm cao nhưng có nhiều mục “sẽ phát triển sau” chưa chứng minh** cần được xếp hạng với trạng thái và rủi ro minh bạch. Khi đưa ra kiến nghị, nêu rõ các yêu cầu Pending, những điều kiện phải hoàn tất trước ký hợp đồng hoặc cổng thiết kế, kế hoạch thoái lui nếu PoC không đạt và tác động nếu phải chuyển sang phương án dự phòng.

### 10.1. Hồ sơ khuyến nghị trình hội đồng

Bộ hồ sơ cần đủ để người có thẩm quyền hiểu **vì sao lựa chọn này phục vụ mục tiêu triển khai và vận hành ERP**:

1. Phạm vi ERP, kịch bản nghiệp vụ, hệ thống liên quan, yêu cầu tải và giới hạn được phê duyệt.
2. Danh mục yêu cầu có phiên bản, gate, trọng số và rubric công khai.
3. Kết quả gate Pass/Fail/Pending theo từng ứng viên, có chứng cứ truy xuất.
4. Bảng điểm chi tiết theo người chấm và bảng tổng hợp, các bất đồng đã xử lý.
5. Tập demo/PoC, test report, điểm chưa được chứng minh và mức tin cậy.
6. Fit–gap, rủi ro vận hành/triển khai, phương án giảm thiểu và sự phụ thuộc về tích hợp, dữ liệu, kiểm thử.
7. Phân tích độ nhạy và điều kiện cho khuyến nghị; kết quả TCO/đối tác/hợp đồng từ các luồng đánh giá tương ứng.
8. Quyết định có thẩm quyền, điều kiện kèm theo, owner, hạn và quy tắc cập nhật nếu phạm vi thay đổi.

Quyết định lựa chọn giải pháp không thay thế các mốc chấp thuận thiết kế, SIT/UAT, đối soát chuyển đổi dữ liệu hoặc go/no-go sau này. Những cam kết từ vòng đánh giá cần được đưa thành tiêu chí nghiệm thu và backlog triển khai để không bị thất lạc.

## 11. Lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chấm theo danh sách tính năng có/không | Không thấy quy trình đầu-cuối, ngoại lệ, khối lượng cấu hình | Scripted demo với dữ liệu và kết quả đối chiếu. |
| Dùng trọng số tự phát sau demo | Kết quả dễ bị dẫn dắt bởi cảm tính, không công bằng | Chốt tiêu chí, rubric, trọng số, gate trước vòng chấm. |
| Gộp gate vào điểm trung bình | Một lỗi kiểm soát trọng yếu bị các điểm mạnh khác che | Đánh giá Pass/Fail/Pending riêng trước khi xếp hạng. |
| Coi claim marketing là bằng chứng | Chức năng chưa hề chạy trên sản phẩm/cấu hình đề xuất | Phân tầng chứng cứ, yêu cầu PoC cho điểm trọng yếu. |
| Không thử lỗi tích hợp | Giao dịch trùng, mất hoặc lệch số liệu khi go-live | Thử retry, duplicate, timeout, out-of-order, đối soát và cảnh báo. |
| NFR viết quá chung | Không thể đo, ký nghiệm thu hoặc xử lý tranh chấp | Chốt ngưỡng, tải, tập dữ liệu, môi trường và phương pháp đo. |
| Lấy trung bình điểm cá nhân để giải quyết bất đồng | Che khuất thiếu bằng chứng hoặc hiểu khác yêu cầu | Hiệu chỉnh rubric, chạy lại testcase, lưu biên bản giải thích. |
| Đánh giá chức năng, tích hợp, NFR như ba đảo riêng | Giải pháp tốt từng mảnh nhưng hỏng quy trình xuyên luồng | Liên kết ID yêu cầu và PoC E2E, đo kết quả nghiệp vụ cuối cùng. |
| Bỏ qua vận hành và nâng cấp | Chi phí kỹ thuật và sự cố xuất hiện sau go-live | Kiểm chứng audit, monitoring, rollback, SLA, chính sách phiên bản. |
| Thay đổi điểm mà không lưu phiên bản | Không thể tái lập quyết định của hội đồng | Lưu dữ liệu gốc, log thay đổi, người phê duyệt và ngày chốt. |

## 12. Bài tập thực hành và tự đối chiếu

**Bối cảnh giả định:** doanh nghiệp bán lẻ có 30 cửa hàng, cần ERP kế toán–kho–mua hàng, tích hợp POS/WMS và báo cáo nhanh. Nhóm dự án đã phê duyệt các trọng số kỹ thuật **chức năng 40%, tích hợp 35%, NFR 25%**. Một điều kiện bắt buộc là **RPO tối đa 1 giờ** cho dữ liệu giao dịch liên quan đến hệ thống trọng yếu. Hai ứng viên đã trải qua vòng demo và một phần PoC:

| Thông tin | Ứng viên X | Ứng viên Y |
|---|---:|---:|
| Chức năng (0–5) | 4,5 | 4,1 |
| Tích hợp (0–5) | 2,5 | 4,0 |
| NFR (0–5) | 4,0 | 3,8 |
| RPO đo được trong diễn tập (một lần, điều kiện thử đã xác nhận) | 90 phút | 40 phút |

**Câu hỏi:**

1. Tính điểm kỹ thuật của X và Y theo trọng số đã duyệt, chưa xét gate.
2. Xếp loại gate RPO của từng ứng viên; có được chọn X nếu điểm tổng cao hơn không?
3. Liệt kê ba phép kiểm chứng cần thiết trước khuyến nghị cho Y và nêu ai xác nhận.
4. Nếu X đưa ra kiến trúc mới cam kết giảm RPO xuống 30 phút, hội đồng nên yêu cầu điều gì trước khi thay đổi kết luận?

**Gợi ý tự đối chiếu:**

1. X = \(40\times4{,}5/5+35\times2{,}5/5+25\times4{,}0/5=36+17{,}5+20=73{,}5\). Y = \(40\times4{,}1/5+35\times4{,}0/5+25\times3{,}8/5=32{,}8+28+19=79{,}8\). Y dẫn đầu cả trước khi xét gate.
2. X **Fail** gate RPO (90 phút > 60 phút). Y **Pass** ở phép thử đã nêu (40 phút ≤ 60 phút), nhưng cần kiểm tra môi trường, quy trình và độ lặp lại trước khi công nhận kết quả đại diện toàn hệ thống. Không thể dùng điểm tổng để bù gate bị vi phạm.
3. Ví dụ: chạy kịch bản POS → ERP → WMS và đối soát giao dịch (chủ nghiệp vụ và kiến trúc sư tích hợp); thử lỗi trùng/mất kết nối cùng quan sát cảnh báo và replay (QA/vận hành); diễn tập khôi phục với dữ liệu/tải tương đương sản xuất, đo RPO/RTO và kiểm tra tính toàn vẹn (DR, vận hành, bảo mật khi cần). Phạm vi thực tế quyết định danh sách cuối.
4. Yêu cầu thiết kế chi tiết, tác động chi phí–độ phức tạp–lịch, cam kết hỗ trợ và **diễn tập lại có bằng chứng**. Chỉ sau khi vượt gate bằng phép thử đại diện và được người có thẩm quyền xác nhận, X mới có thể được đưa lại vào tập ứng viên đủ điều kiện; không sửa hồi tố kết quả thử cũ.

## 13. Checklist trước khi công bố kết quả chấm

- [ ] Danh mục yêu cầu có ID, phiên bản, chủ sở hữu, phạm vi, kịch bản và tiêu chí chấp nhận.
- [ ] Các điều kiện loại trừ đã được phê duyệt, phân biệt Pass/Fail/Pending có căn cứ.
- [ ] Trọng số tổng bằng 100%, đúng mục tiêu kinh doanh và chốt trước chấm.
- [ ] Rubric 0–5 có mốc rõ; người chấm được hiệu chỉnh cách hiểu.
- [ ] Mọi ứng viên chạy cùng kịch bản và tiêu chuẩn đo, khác biệt môi trường được ghi rõ.
- [ ] Điểm chức năng dựa trên luồng đầu-cuối và cách đạt thực tế (native/config/extension).
- [ ] Tích hợp được thử cả đường thành công, lỗi, chống trùng, phục hồi và đối soát.
- [ ] NFR có đơn vị, tải, ngưỡng, môi trường, thời gian đo và bằng chứng phù hợp.
- [ ] Các kết quả chưa chứng minh, rủi ro và khoảng trống có người xử lý, hạn và kế hoạch PoC.
- [ ] Điểm tổng, phép tính, phân tích độ nhạy và lý do khuyến nghị được lưu lại.
- [ ] Điều kiện thương mại, TCO, đối tác triển khai và hợp đồng được đánh giá trong luồng phù hợp trước quyết định cuối.
- [ ] Cam kết của nhà cung cấp được chuyển thành tiêu chí hợp đồng và nghiệm thu trong kế hoạch triển khai ERP.

**Kết luận:** Một bảng điểm ERP hữu ích không chỉ tạo ra một con số xếp hạng. Nó kết nối **yêu cầu → kịch bản → bằng chứng → điểm → rủi ro → quyết định → tiêu chí nghiệm thu**. Tách gate khỏi điểm, đo đúng khả năng tích hợp và NFR, và công bố rõ giả định giúp doanh nghiệp chọn giải pháp có khả năng triển khai, kiểm thử, di chuyển dữ liệu và vận hành thực tế.
