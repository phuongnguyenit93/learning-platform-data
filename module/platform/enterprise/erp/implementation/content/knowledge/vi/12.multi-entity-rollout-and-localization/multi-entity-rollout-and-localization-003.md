# Lập danh sách ngoại lệ theo quốc gia, nguồn yêu cầu, ngày hiệu lực và người xác nhận

## 1. Vì sao triển khai ERP nhiều quốc gia cần một danh sách ngoại lệ?

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, nghiệm thu, chuyển đổi hệ thống và hỗ trợ vận hành. Khi triển khai trên nhiều quốc gia hoặc nhiều pháp nhân, một quy trình toàn cầu thường phải đáp ứng những khác biệt về kế toán, thuế, hóa đơn, ngôn ngữ, tiền tệ, ngân hàng, bảo vệ dữ liệu, lưu trữ hồ sơ và cách vận hành tại địa phương.

Nếu nhóm dự án chỉ ghi “Việt Nam cần hóa đơn điện tử”, “đơn vị ở nước B dùng tài khoản khác” hoặc “pháp nhân C có báo cáo riêng”, đội cấu hình không biết **yêu cầu nào bắt buộc, yêu cầu đến từ đâu, áp dụng cho ai, bắt đầu từ ngày nào, ai chịu trách nhiệm xác nhận và bằng chứng nào chứng minh đã đáp ứng**. Khi go-live, một quy tắc có thể bị áp dụng sai pháp nhân, sai thời điểm hoặc theo một phiên bản văn bản đã hết hiệu lực.

**Danh sách ngoại lệ theo quốc gia (country exception register)** là hồ sơ kiểm soát tập trung, liên kết từng khác biệt địa phương với nguồn yêu cầu, phạm vi áp dụng, ngày hiệu lực, người chịu trách nhiệm, người xác nhận, quyết định thiết kế và bằng chứng triển khai. Đây là một phần của quản trị thiết kế đa pháp nhân, không chỉ là bảng ghi chú pháp lý.

Sau bài này, người học có thể:

1. Phân biệt yêu cầu bắt buộc theo quốc gia với chính sách tập đoàn, điều kiện hợp đồng, khác biệt vận hành và sở thích người dùng.
2. Xác định nguồn yêu cầu và đánh giá độ tin cậy, phạm vi, phiên bản, ngày ban hành/ngày hiệu lực.
3. Thiết kế các trường của exception register để truy vết từ nguồn đến pháp nhân, quy trình, cấu hình, kiểm thử và nghiệm thu.
4. Chỉ định đúng chủ sở hữu và người xác nhận nội bộ; xử lý trường hợp nguồn mâu thuẫn, chưa rõ hoặc thay đổi.
5. Quản lý ngày hiệu lực, chuyển tiếp, dữ liệu lịch sử và rollout theo từng quốc gia/pháp nhân.
6. Biến ngoại lệ thành quyết định fit-gap, yêu cầu ERP, kiểm thử SIT/UAT, tiêu chí cutover và hoạt động cập nhật sau go-live.

**Nguyên tắc quan trọng:** tên quốc gia trong một dòng dữ liệu không đủ để xác định quy định áp dụng. Phải xét pháp nhân, loại giao dịch, địa điểm, vai trò của tổ chức, loại thuế/chứng từ, thời điểm phát sinh và điều khoản liên quan. Bài này hướng dẫn phương pháp quản trị; mọi kết luận pháp lý/kế toán cụ thể phải được chuyên gia và người có thẩm quyền của doanh nghiệp xác nhận theo nguồn hiện hành.

## 2. Phân biệt “ngoại lệ quốc gia” với các loại khác biệt

Không phải mọi khác biệt địa phương đều là ngoại lệ pháp lý. Trước khi đưa vào register, cần phân loại đúng để giao đúng người và không biến yêu cầu tùy chọn thành điều kiện tuân thủ.

| Loại khác biệt | Bản chất | Ví dụ minh họa | Người xác nhận thích hợp |
|---|---|---|---|
| **Yêu cầu pháp lý/quy định** | Nghĩa vụ bắt buộc theo luật, quy định, hướng dẫn có thẩm quyền hoặc quyết định áp dụng cho chủ thể/giao dịch. | Hình thức chứng từ, nghĩa vụ báo cáo hoặc thời hạn lưu trữ theo phạm vi luật định. | Pháp chế/tuân thủ cùng chuyên gia chuyên ngành và chủ quy trình. |
| **Kế toán/thuế địa phương** | Quy tắc ghi nhận, phân loại, kê khai, thuế suất, thời điểm hoặc dữ liệu bắt buộc theo chế độ áp dụng. | Yêu cầu trường dữ liệu hóa đơn, phân loại thuế hoặc biểu mẫu báo cáo theo địa bàn. | Finance/Tax Owner và chuyên gia kế toán/thuế; pháp chế khi cần. |
| **Chính sách tập đoàn** | Quy tắc nội bộ áp dụng xuyên pháp nhân, có thể nghiêm ngặt hơn mức tối thiểu pháp luật. | Hạn mức phê duyệt mua hàng chung, chính sách SoD, quy tắc quản trị nhà cung cấp. | Process Owner, Finance/Control Owner và cấp quản trị chính sách. |
| **Điều khoản hợp đồng** | Nghĩa vụ phát sinh từ hợp đồng với khách hàng, nhà cung cấp, ngân hàng hoặc đối tác. | Ngôn ngữ hợp đồng, lịch thanh toán, định dạng trao đổi dữ liệu. | Chủ hợp đồng, Procurement/Legal, Finance hoặc bộ phận nghiệp vụ. |
| **Thực tiễn vận hành địa phương** | Cách làm cần thiết để quy trình hoạt động tại thị trường, nhưng không mặc nhiên là nghĩa vụ pháp luật. | Lịch giao nhận, kênh xác minh nhà cung cấp hoặc cách phối hợp với đơn vị dịch vụ. | Country/Entity Process Owner và Operations. |
| **Khả năng nền tảng/localization** | Chức năng được sản phẩm/edition hỗ trợ, có thể cần cấu hình, license hoặc add-on. | Bộ mẫu báo cáo, định dạng ngày, bộ mã thuế hoặc giao diện địa phương. | Solution Architect/ERP Product Owner; nhà cung cấp cung cấp bằng chứng. |
| **Sở thích/tiện ích người dùng** | Mong muốn về giao diện hoặc thói quen, không phải yêu cầu bắt buộc. | Giữ nguyên thứ tự cột của bảng tính cũ. | Business Owner quyết định giá trị và ưu tiên. |

### 2.1. Không dùng nhãn “legal” khi chưa có căn cứ

Một yêu cầu chỉ nên gắn nhãn **Legal/Regulatory** khi đã có nguồn phù hợp và đã xác định được phạm vi áp dụng. Câu nói “thị trường nào cũng làm vậy”, email của một người dùng, bản trình bày của nhà cung cấp hoặc một mẫu Excel cũ không tự trở thành nguồn pháp lý.

Nếu chưa xác minh được, dùng trạng thái như **NEEDS_SOURCE_VALIDATION** hoặc **PENDING_CONFIRMATION**, ghi rõ ai cần xác minh và hạn xử lý. Không chuyển một nhận định chưa có căn cứ thành cấu hình bắt buộc.

### 2.2. Một yêu cầu có thể có nhiều lớp

Ví dụ doanh nghiệp quy định mọi hóa đơn mua hàng phải có PO; pháp luật địa phương lại có các trường chứng từ bắt buộc riêng; hợp đồng nhà cung cấp quy định cách gửi hóa đơn; ERP có một bộ trường chuẩn. Đây là **nhiều lớp yêu cầu cùng tác động đến một quy trình**. Register phải lưu từng nguồn hoặc liên kết các nguồn riêng, không gộp thành một dòng “hóa đơn địa phương” khiến không biết lớp nào thay đổi khi một nguồn hết hiệu lực.

## 3. Xác định đúng phạm vi quốc gia, pháp nhân và giao dịch

Một ngoại lệ cần có **đối tượng áp dụng** chính xác. “Áp dụng tại Việt Nam” có thể chưa đủ nếu tập đoàn có nhiều pháp nhân, chi nhánh, loại hình kinh doanh, kho, đơn vị đăng ký thuế hoặc vai trò khác nhau.

### 3.1. Các chiều phạm vi nên thu thập

| Chiều phạm vi | Câu hỏi phải trả lời |
|---|---|
| **Quốc gia/jurisdiction** | Quốc gia, vùng lãnh thổ, bang/tỉnh hoặc khu vực pháp lý nào có liên quan? |
| **Pháp nhân** | Pháp nhân đăng ký, đơn vị hạch toán, chi nhánh hoặc cơ sở thường trú nào là chủ thể? |
| **Vai trò trong giao dịch** | Đơn vị là bên bán, bên mua, bên nhập khẩu, bên xuất khẩu, bên xử lý dữ liệu hay bên lưu trữ? |
| **Loại giao dịch** | Mua hàng, bán hàng, dịch vụ, nhập khẩu, xuất khẩu, tài sản, lương, thanh toán, giao dịch nội bộ? |
| **Đối tượng/địa điểm** | Kho, cửa hàng, văn phòng, nhà máy, kênh bán, loại sản phẩm hoặc nhóm khách hàng nào? |
| **Hệ thống và quy trình** | ERP, WMS, POS, ngân hàng, cổng hóa đơn, hệ thống nhân sự hoặc hệ thống báo cáo nào chịu tác động? |
| **Thời gian** | Ngày ban hành, ngày có hiệu lực, ngày chuyển tiếp, ngày áp dụng nội bộ và kỳ giao dịch nào? |
| **Ngoại lệ/điều kiện** | Có ngưỡng giá trị, loại chủ thể, loại chứng từ, điều kiện miễn trừ hoặc trường hợp chuyển tiếp không? |

### 3.2. Phân biệt địa điểm với chủ thể pháp lý

Hàng hóa có thể được giao ở quốc gia A, hóa đơn do pháp nhân B phát hành, hợp đồng ký bởi pháp nhân C và tiền thanh toán từ tài khoản của pháp nhân D. Không thể chỉ lấy địa chỉ kho làm căn cứ xác định toàn bộ yêu cầu thuế, kế toán hoặc dữ liệu. Cần mô tả **vai trò từng pháp nhân trong giao dịch** và nhờ chuyên gia có trách nhiệm xác nhận cách áp dụng.

Đối với giao dịch xuyên biên giới, register có thể cần nhiều phạm vi liên kết: **quốc gia của bên bán, quốc gia của bên mua, nơi giao hàng, nơi tiêu dùng dịch vụ, nơi lưu trữ/xử lý dữ liệu và loại tiền thanh toán**. Những yếu tố này là đầu vào để chuyên gia đánh giá; không tự suy ra kết luận pháp lý chỉ từ một trường Country.

### 3.3. Dùng mã định danh ổn định

Nên dùng mã chuẩn cho **Country/Jurisdiction**, **Legal Entity**, **Business Unit**, **Process**, **System**, **Requirement** và **Exception**. Tên hiển thị có thể thay đổi do ngôn ngữ hoặc tái cấu trúc, nhưng mã liên kết phải ổn định để truy vết qua các phiên bản.

| Mã | Ý nghĩa minh họa |
|---|---|
| **CTRY-VN** | Quốc gia Việt Nam trong danh mục nội bộ. |
| **LE-VN01** | Pháp nhân Việt Nam số 01. |
| **PROC-P2P** | Quy trình Procure-to-Pay. |
| **SYS-ERP** | Hệ thống ERP đích. |
| **EX-VN-P2P-001** | Ngoại lệ P2P đầu tiên trong phạm vi LE-VN01. |

Mã ví dụ chỉ minh họa cách đặt tên; phải tuân theo quy ước dữ liệu chủ thực tế của chương trình.

## 4. Phân loại nguồn yêu cầu và đánh giá độ tin cậy

Register cần ghi **nguồn gốc của từng yêu cầu**, không chỉ ghi tên người gửi. Nguồn cho biết vì sao quy tắc tồn tại và ai có thể xác minh khi nội dung thay đổi.

### 4.1. Nhóm nguồn thường gặp

| Nhóm nguồn | Ví dụ tài liệu | Nội dung cần trích xuất |
|---|---|---|
| **Văn bản pháp luật/quy định chính thức** | Luật, nghị định, thông tư, quyết định hoặc văn bản được cơ quan có thẩm quyền ban hành. | Số/ký hiệu, cơ quan ban hành, điều/khoản, ngày ban hành, ngày hiệu lực, phạm vi và điều khoản chuyển tiếp. |
| **Hướng dẫn của cơ quan quản lý** | Tài liệu hướng dẫn, thông báo, FAQ hoặc cổng thông tin chính thức. | Tính chất bắt buộc/hướng dẫn, ngày cập nhật, phạm vi và văn bản gốc liên quan. |
| **Chuẩn mực/chế độ chuyên ngành** | Chuẩn mực kế toán, quy tắc báo cáo, yêu cầu ngành hoặc chuẩn dữ liệu. | Phiên bản, tổ chức ban hành, chủ thể áp dụng, ngày hiệu lực và cách chuyển đổi. |
| **Chính sách tập đoàn** | Global Finance Policy, Procurement Policy, Data Protection Policy, Security Standard. | Chủ sở hữu chính sách, cấp phê duyệt, phạm vi pháp nhân, phiên bản và ngày hiệu lực nội bộ. |
| **Hợp đồng/thỏa thuận** | Hợp đồng khách hàng/nhà cung cấp, SLA, thỏa thuận ngân hàng, phụ lục xử lý dữ liệu. | Các bên, điều khoản, thời hạn, ngày hiệu lực, phạm vi dịch vụ và trách nhiệm. |
| **Ý kiến chuyên gia** | Memo của pháp chế, tư vấn thuế, kế toán, kiểm toán hoặc chuyên gia địa phương. | Người/đơn vị phát hành, năng lực/phạm vi, giả định, ngày tư vấn, nguồn được viện dẫn và giới hạn. |
| **Tài liệu sản phẩm ERP** | Product documentation, release note, localization guide, configuration guide. | Sản phẩm, edition, release, module, điều kiện license/cấu hình và giới hạn hỗ trợ. |
| **Bằng chứng vận hành** | SOP, log, mẫu chứng từ, kết quả kiểm toán, biên bản quy trình hiện tại. | Đơn vị sở hữu, thời điểm, mức độ đại diện và vấn đề cần xác nhận. |
| **Yêu cầu người dùng** | Workshop note, ticket, đề xuất cải tiến. | Người đề xuất, vấn đề kinh doanh, tần suất, lợi ích và việc đã được chủ quy trình xác nhận hay chưa. |

### 4.2. Xác minh nguồn chính thức

Với nguồn pháp lý/quy định, tối thiểu ghi:

- Tên văn bản hoặc tài liệu và **số/ký hiệu** nếu có.
- Cơ quan/tổ chức ban hành và **đường dẫn hoặc vị trí lưu trữ** có thể truy cập.
- Điều, khoản, mục, phụ lục hoặc đoạn cụ thể làm căn cứ.
- Ngày ban hành, ngày công bố (nếu có), ngày hiệu lực và ngày hết hiệu lực/thay thế nếu đã biết.
- Điều khoản sửa đổi, bổ sung, chuyển tiếp hoặc quy định liên quan.
- Ngày người phụ trách kiểm tra lại nguồn và người soát xét.

Không dựa vào bản sao không rõ nguồn, bài viết marketing hoặc kết quả tìm kiếm rời rạc để xác nhận nghĩa vụ. Có thể dùng nguồn thứ cấp để tìm đầu mối, nhưng cần truy về nguồn có thẩm quyền hoặc nhận xác nhận chuyên môn theo quy trình doanh nghiệp.

### 4.3. Chấm mức độ tin cậy của bằng chứng

| Mức | Mô tả | Cách dùng |
|---|---|---|
| **A – Nguồn có thẩm quyền, còn hiệu lực đã xác minh** | Có nguồn chính thức/điều khoản có hiệu lực, phạm vi áp dụng và điều khoản cụ thể đã được chuyên gia xác nhận. | Có thể làm căn cứ thiết kế sau khi người chịu trách nhiệm nội bộ phê duyệt. |
| **B – Nguồn chính thức nhưng cần xác minh phạm vi/diễn giải** | Có văn bản/tài liệu chính thức nhưng còn điểm chưa rõ về chủ thể, trường hợp áp dụng hoặc chuyển tiếp. | Mở action để pháp chế/Finance/Tax xác minh trước khi chốt. |
| **C – Ý kiến chuyên gia hoặc chính sách nội bộ** | Có memo, SOP hoặc quyết định nhưng cần kiểm tra thẩm quyền, phiên bản hoặc nguồn viện dẫn. | Dùng có điều kiện sau khi xác nhận người phê duyệt và phạm vi. |
| **D – Thông tin tham khảo/chưa xác nhận** | Email, workshop note, trang thứ cấp, mẫu cũ hoặc nhận định chưa có căn cứ đầy đủ. | Chỉ tạo giả thuyết; không coi là yêu cầu bắt buộc hoặc điều kiện nghiệm thu. |

Mức tin cậy **không thay thế phán đoán chuyên môn**. Một văn bản chính thức vẫn có thể không áp dụng cho pháp nhân hoặc giao dịch cụ thể; một memo chuyên gia có thể giải thích cách áp dụng nhưng cần cập nhật khi nguồn gốc thay đổi.

## 5. Thiết kế exception register: trường dữ liệu tối thiểu

Register nên là một bảng có mã duy nhất, quản lý phiên bản và có thể lọc theo quốc gia, pháp nhân, quy trình, ngày hiệu lực, trạng thái, owner và người xác nhận. Nếu có nhiều nguồn cho một ngoại lệ, nên quản lý **source record riêng** và liên kết với exception ID thay vì nhồi nhiều trích dẫn vào một ô.

### 5.1. Nhóm trường định danh và phạm vi

| Trường | Mục đích | Ví dụ định dạng |
|---|---|---|
| **Exception ID** | Mã duy nhất không tái sử dụng. | EX-VN-P2P-001 |
| **Title / Description** | Tên ngắn và mô tả kết quả cần đạt. | Lưu trữ chứng từ mua theo yêu cầu địa phương. |
| **Country/Jurisdiction** | Quốc gia/vùng pháp lý áp dụng. | CTRY-VN |
| **Legal Entity / Site** | Pháp nhân, chi nhánh, kho hoặc địa điểm chịu tác động. | LE-VN01; K01 |
| **Process / Subprocess** | Quy trình bị ảnh hưởng. | P2P / Supplier Invoice |
| **System / Module** | Hệ thống và phân hệ liên quan. | ERP/AP/Document Management |
| **Transaction scope** | Loại giao dịch, đối tượng, ngưỡng và điều kiện. | Hóa đơn mua hàng thuộc pháp nhân cụ thể. |
| **Requirement type** | Legal, Tax, Accounting, Group Policy, Contract, Operational, Product hoặc Preference. | LEGAL |
| **Requirement ID** | Liên kết tới yêu cầu nghiệp vụ/kiểm soát. | REQ-AP-021 |

### 5.2. Nhóm trường nguồn và ngày hiệu lực

| Trường | Mục đích |
|---|---|
| **Source ID / Source Type** | Mã nguồn, loại nguồn và đơn vị ban hành. |
| **Source Title / Reference** | Tên, số/ký hiệu, điều/khoản/mục hoặc điều khoản hợp đồng. |
| **Source URL / Repository Link** | Vị trí bản nguồn được kiểm soát, quyền truy cập và phiên bản lưu. |
| **Issue/Publication Date** | Ngày ban hành hoặc công bố; nếu không áp dụng thì ghi rõ. |
| **Effective From** | Ngày yêu cầu bắt đầu có hiệu lực đối với phạm vi đã xác định. |
| **Effective To / Superseded On** | Ngày hết hiệu lực hoặc ngày bị thay thế; không để trống mơ hồ nếu đã biết. |
| **Transition Rule** | Quy định chuyển tiếp, ngày nộp hồ sơ, giao dịch tồn, hợp đồng cũ hoặc kỳ áp dụng. |
| **Internal Adoption Date** | Ngày doanh nghiệp quyết định áp dụng nếu khác ngày hiệu lực pháp lý. |
| **Last Verified Date** | Ngày nguồn và phạm vi được kiểm tra gần nhất. |
| **Next Review Date / Trigger** | Ngày rà soát định kỳ hoặc sự kiện kích hoạt rà soát sớm. |

**Không dùng một trường Effective Date duy nhất** nếu cần phân biệt ngày văn bản ban hành, ngày có hiệu lực, ngày doanh nghiệp triển khai và ngày bắt đầu áp dụng cho giao dịch. Các ngày có ý nghĩa khác nhau và cần được giữ riêng.

### 5.3. Nhóm trường sở hữu, quyết định và bằng chứng

| Trường | Mục đích |
|---|---|
| **Business Owner** | Người chịu trách nhiệm nghiệp vụ và kết quả vận hành. |
| **Source/Legal Reviewer** | Người chuyên môn xác minh nguồn và phạm vi. |
| **Internal Confirmer** | Người có thẩm quyền xác nhận yêu cầu được hiểu và áp dụng đúng. |
| **Approver / Decision Authority** | Cấp phê duyệt quyết định thiết kế, rủi ro hoặc ngoại lệ. |
| **Implementing Owner** | Người/đội chịu trách nhiệm cấu hình, phát triển, tích hợp hoặc thay đổi SOP. |
| **Affected Stakeholders** | Finance, Tax, Legal, IT, Security, Operations, Procurement, HR… tùy trường hợp. |
| **Decision / Resolution** | Quyết định đổi quy trình, cấu hình, mở rộng, giữ hệ thống ngoài hoặc không áp dụng. |
| **Evidence / Test IDs** | Link tài liệu, thiết kế, cấu hình, SIT/UAT, đối soát và biên bản ký. |
| **Status / Risk / Priority** | Trạng thái, mức rủi ro, ưu tiên và lý do. |
| **Version / Change History** | Phiên bản, ngày thay đổi, người thay đổi, lý do và phê duyệt. |

### 5.4. Trạng thái quản lý đề xuất

| Trạng thái | Ý nghĩa |
|---|---|
| **IDENTIFIED** | Đã ghi nhận nhu cầu/khác biệt nhưng chưa xác minh nguồn. |
| **SOURCE_PENDING** | Đang tìm hoặc chờ bản nguồn có thẩm quyền. |
| **UNDER_REVIEW** | Nguồn đã có, chuyên gia đang đánh giá phạm vi/diễn giải. |
| **CONFIRMED** | Nguồn, phạm vi, ngày hiệu lực và người xác nhận đã rõ. |
| **DESIGN_APPROVED** | Quyết định xử lý và phương án thiết kế đã được phê duyệt. |
| **IMPLEMENTING** | Đang cấu hình, phát triển, tích hợp hoặc thay đổi quy trình. |
| **TESTING** | Đang kiểm thử và thu thập bằng chứng. |
| **ACCEPTED** | Chủ quy trình/chủ kiểm soát xác nhận đạt tiêu chí áp dụng. |
| **ACTIVE** | Đang có hiệu lực vận hành trong phạm vi đã phê duyệt. |
| **SUPERSEDED** | Bị thay thế bởi yêu cầu/phiên bản mới; giữ lịch sử. |
| **RETIRED / NOT_APPLICABLE** | Đã ngừng áp dụng hoặc được xác nhận không thuộc phạm vi; phải có lý do và người duyệt. |

Không chuyển thẳng từ **IDENTIFIED** sang **ACTIVE** chỉ vì một người ghi nhận “đã xử lý”. Cần có nguồn, xác nhận, quyết định, triển khai, kiểm thử và phê duyệt theo các bước phù hợp mức rủi ro.

## 6. Quy định ngày hiệu lực và vòng đời của yêu cầu

Ngày hiệu lực thường là phần dễ bị bỏ sót nhất khi rollout nhiều pháp nhân. Một quy định có thể được ban hành hôm nay nhưng chỉ có hiệu lực sau vài tháng; có thể có thời kỳ chuyển tiếp; hoặc doanh nghiệp chọn áp dụng nội bộ sớm hơn nếu được phép. Ngược lại, một phiên bản phần mềm mới có thể phát hành sau ngày văn bản có hiệu lực, tạo ra khoảng trống tuân thủ.

### 6.1. Các loại ngày cần lưu

| Loại ngày | Câu hỏi |
|---|---|
| **Issue Date** | Cơ quan/tổ chức ban hành ngày nào? |
| **Publication Date** | Nguồn được công bố/chính thức truy cập ngày nào? |
| **Effective From** | Quy định bắt đầu áp dụng ngày nào? |
| **Effective To** | Có ngày hết hiệu lực hoặc bị thay thế không? |
| **Transition Start/End** | Có giai đoạn chuyển tiếp, đối tượng cũ/mới hoặc hạn hoàn tất không? |
| **Transaction/Event Date** | Giao dịch thực tế phát sinh khi nào? |
| **Document Date** | Chứng từ mang ngày nào? |
| **Posting Date/Period** | Kế toán ghi nhận vào ngày/kỳ nào theo chính sách? |
| **Internal Go-live Date** | Pháp nhân bắt đầu dùng quy trình/hệ thống mới khi nào? |
| **Verification Date** | Người chịu trách nhiệm đã kiểm tra nguồn lần cuối khi nào? |

Ngày hiệu lực của quy định **không tự động bằng ngày go-live**. Nếu nghĩa vụ bắt đầu trước khi hệ thống mới sẵn sàng, cần phương án tuân thủ tạm thời có người chịu trách nhiệm và thời hạn, được phê duyệt đúng cấp; không ghi “sẽ xử lý sau go-live” nếu đã có nguy cơ vi phạm.

### 6.2. Quy tắc áp dụng theo thời gian

Một rule cần nêu rõ điều kiện xác định phiên bản áp dụng:

- Theo **ngày sự kiện nghiệp vụ** (ví dụ ngày giao/nhận hàng).
- Theo **ngày chứng từ** (ví dụ ngày hóa đơn) nếu chính sách/pháp lý xác định.
- Theo **ngày ghi nhận/hạch toán** khi quy định yêu cầu.
- Theo **kỳ kê khai hoặc kỳ báo cáo**.
- Theo **ngày ký hợp đồng/ngày bắt đầu dịch vụ** trong trường hợp có điều khoản chuyển tiếp.

Không chọn ngày tiện nhất cho phần mềm. Finance/Tax/Legal cần xác nhận **ngày nào quyết định phiên bản rule** cho từng loại giao dịch, bao gồm giao dịch xuyên kỳ, hóa đơn điều chỉnh, chứng từ đến muộn và hàng trả lại.

### 6.3. Ví dụ chuyển tiếp giả định

**Ví dụ hoàn toàn giả định, không mô tả quy định của quốc gia cụ thể:** một yêu cầu mới về cấu trúc chứng từ có ngày hiệu lực **01/10/2027**. Tài liệu chuyển tiếp cho phép một nhóm hợp đồng ký trước ngày **01/07/2027** tiếp tục dùng cấu trúc cũ đến khi kết thúc hợp đồng, nếu đáp ứng các điều kiện được nêu. Doanh nghiệp có:

- Hợp đồng A ký ngày **15/06/2027**, dự kiến hết hạn **31/12/2027**.
- Hợp đồng B ký ngày **10/07/2027**, dự kiến hết hạn **31/12/2027**.
- Quy trình ERP được triển khai cho cả hai hợp đồng từ **01/10/2027**.

Không thể chỉ nhìn ngày go-live để áp dụng cùng một cấu trúc cho cả A và B. Cần lưu **điều khoản chuyển tiếp, điều kiện đủ/không đủ, chủ thể xác nhận, thời hạn kết thúc chuyển tiếp và cách test**. Nếu nguồn không xác nhận được hợp đồng A thực sự đủ điều kiện, phải giữ trạng thái chờ xác minh, không tự áp dụng ngoại lệ.

### 6.4. Quản lý phiên bản theo thời gian

Nên dùng cách quản lý **valid time** (thời gian quy tắc có hiệu lực trong nghiệp vụ) và **recorded time** (thời điểm doanh nghiệp ghi nhận/biết thay đổi). Ví dụ một nguồn được cập nhật ngày 15/09 nhưng có hiệu lực từ 01/10; register ghi cả hai ngày. Nếu đến 20/09 nhóm dự án mới nhận được thông tin, lịch sử phải cho biết **ngày biết thông tin** để đánh giá tác động và trách nhiệm phản ứng.

Khi thay rule:

1. Tạo phiên bản hoặc bản ghi thay thế; không xóa nội dung cũ.
2. Lưu ngày hiệu lực mới và quan hệ **supersedes** với phiên bản trước.
3. Xác định giao dịch đã phát sinh trước ngày hiệu lực mới xử lý theo rule nào.
4. Chốt dữ liệu/cấu hình cần thay, người chịu trách nhiệm và ngày hoàn thành.
5. Chạy test chuyển tiếp, test giao dịch cũ và mới, kiểm báo cáo kỳ.
6. Lưu quyết định, nguồn, bằng chứng, thông báo và ngày đưa vào vận hành.

## 7. Ai xác nhận? Phân biệt người tìm nguồn, người sở hữu và người phê duyệt

Một nguồn chính thức có thể xác định nghĩa vụ, nhưng trong doanh nghiệp vẫn cần **một người nội bộ chịu trách nhiệm xác nhận cách áp dụng cho pháp nhân và quy trình**. Không nên để BA, nhà cung cấp ERP hoặc người nhập dữ liệu tự kết luận nghĩa vụ pháp lý.

### 7.1. Các vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| **Country/Entity Owner** | Chịu trách nhiệm cuối về phạm vi vận hành của pháp nhân tại quốc gia; bảo đảm có người xác nhận và nguồn lực triển khai. |
| **Legal/Compliance Reviewer** | Xác minh nguồn, phạm vi chủ thể, nghĩa vụ, điều khoản chuyển tiếp và rủi ro pháp lý. |
| **Tax Owner** | Xác nhận yêu cầu thuế, chứng từ, kê khai, thời điểm và dữ liệu thuế trong phạm vi được giao. |
| **Finance/Accounting Owner** | Xác nhận ghi nhận, sổ sách, kỳ, báo cáo, lưu trữ và tác động tài chính. |
| **Business Process Owner** | Xác nhận cách quy tắc tác động lên quy trình và tiêu chí nghiệp vụ. |
| **IT/Solution Architect** | Xác minh khả năng nền tảng, edition, cấu hình, tích hợp, dữ liệu và phương án kỹ thuật. |
| **Data Protection/Security Owner** | Xác nhận phạm vi dữ liệu, truy cập, lưu trữ, truyền dữ liệu và kiểm soát an ninh khi liên quan. |
| **Project/PMO** | Quản lý register, lịch, owner, quyết định, thay đổi, phụ thuộc và truy vết. |
| **Approver/Design Authority** | Phê duyệt phương án thiết kế, chấp nhận rủi ro được phép hoặc leo thang theo điều lệ. |
| **Implementation Partner** | Phân tích giải pháp, cung cấp bằng chứng sản phẩm, cấu hình/tích hợp và thực hiện test; không thay thế trách nhiệm xác nhận nội bộ. |

### 7.2. RACI tham khảo

| Hoạt động | Country Owner | Legal/Tax/Finance | Process Owner | IT/Architect | PMO | Design Authority |
|---|---|---|---|---|---|---|
| Phát hiện khác biệt | A | C | R | C | R | I |
| Tìm và xác minh nguồn | C | A/R theo chuyên môn | C | I | C | I |
| Xác định phạm vi áp dụng | A | R/C | R/C | C | C | I |
| Phân tích tác động nghiệp vụ | C | C | A/R | R/C | C | I |
| Đề xuất cấu hình/extension/tích hợp | C | C | C | A/R | C | I |
| Chốt phương án và rủi ro | R/C | C/bắt buộc xác nhận | R/C | C | R | A |
| Kiểm thử và nghiệm thu | C | R theo lĩnh vực | A/R | R | C | I |
| Theo dõi thay đổi nguồn | A | R theo chuyên môn | C | C | R | I |

**RACI cần được điều chỉnh theo điều lệ doanh nghiệp.** Mỗi quyết định phải chỉ rõ một **A cuối cùng** có thẩm quyền; những chữ ký chuyên môn bắt buộc vẫn được thể hiện riêng. Không dùng một bảng RACI chung để suy ra ai có quyền chấp nhận miễn trừ pháp lý hoặc mở kỳ kế toán.

### 7.3. Ai là “người xác nhận” trong register?

Trường **Internal Confirmer** phải ghi **tên hoặc chức danh cụ thể**, đơn vị, phạm vi và ngày xác nhận; không chỉ ghi “Legal”, “Finance” hoặc “địa phương”. Ví dụ:

- **Nguồn và cách diễn giải:** Legal Counsel phụ trách quốc gia xác nhận nguồn/điều khoản.
- **Áp dụng kế toán:** Finance Controller của pháp nhân xác nhận ngày ghi nhận, tài khoản và kỳ.
- **Áp dụng thuế:** Tax Manager xác nhận yêu cầu thuế và dữ liệu phải có.
- **Quy trình:** P2P Process Owner xác nhận tác động lên PR/PO/GR/invoice.
- **Thiết kế:** Design Authority phê duyệt phương án ERP sau khi có ý kiến bắt buộc.

Nếu một người không đủ thẩm quyền cho cả pháp lý và nghiệp vụ, cần **nhiều trường xác nhận**. Người tìm thấy văn bản không mặc nhiên là người có quyền quyết định cách doanh nghiệp triển khai.

## 8. Quy trình tạo và xác nhận một ngoại lệ

~~~mermaid
flowchart TD
    A["Workshop / nguồn mới / audit / thay đổi pháp luật"] --> B["Tạo EX-ID và ghi mô tả, phạm vi sơ bộ"]
    B --> C["Thu thập nguồn, phiên bản, điều/khoản, ngày"]
    C --> D{"Nguồn đủ tin cậy và còn hiệu lực?"}
    D -->|Chưa| E["SOURCE_PENDING: tìm nguồn/xác minh chuyên môn"]
    E --> C
    D -->|Có| F["Legal/Tax/Finance xác nhận phạm vi và ngày áp dụng"]
    F --> G{"Nội bộ đã có owner và người xác nhận?"}
    G -->|Chưa| H["Escalate Country Owner, chỉ định người chịu trách nhiệm"]
    H --> G
    G -->|Có| I["Đánh giá tác động quy trình, dữ liệu, ERP, kiểm soát"]
    I --> J["Đề xuất đổi quy trình / cấu hình / mở rộng / hệ thống ngoài"]
    J --> K["Design Authority phê duyệt và gắn điều kiện"]
    K --> L["Cấu hình / tích hợp / thay SOP / test"]
    L --> M{"Bằng chứng đạt và owner nghiệm thu?"}
    M -->|Không| N["Giữ trạng thái mở, lập action/defect và khắc phục"]
    N --> L
    M -->|Có| O["ACTIVE theo phạm vi và ngày hiệu lực"]
    O --> P["Theo dõi nguồn, review và quản lý phiên bản"]
~~~

### 8.1. Các bước vận hành

1. **Phát hiện:** ghi lại khác biệt từ workshop, kiểm toán, tư vấn, cơ quan quản lý, thay đổi hợp đồng hoặc release ERP.
2. **Đăng ký:** cấp EX-ID, ghi mô tả ngắn, quốc gia, pháp nhân, quy trình và người đề xuất; chưa khẳng định bắt buộc nếu nguồn chưa rõ.
3. **Xác minh nguồn:** lưu tài liệu gốc, đoạn liên quan, ngày ban hành/hiệu lực, phạm vi và điều khoản chuyển tiếp.
4. **Xác nhận nội bộ:** Legal/Tax/Finance/Process Owner ký phần chuyên môn tương ứng; Country Owner bảo đảm trách nhiệm được giao.
5. **Phân tích tác động:** xác định quy trình, dữ liệu, hệ thống, báo cáo, quyền, tích hợp, chi phí và mốc rollout.
6. **Đề xuất xử lý:** đổi quy trình, cấu hình, mở rộng, giữ hệ thống ngoài, thay đổi thủ tục thủ công tạm thời hoặc không áp dụng có căn cứ.
7. **Phê duyệt:** cấp có thẩm quyền chốt thiết kế, chi phí, rủi ro và điều kiện; cập nhật decision log.
8. **Triển khai và kiểm thử:** tạo yêu cầu, cấu hình, mapping, SIT/UAT, đào tạo, migration và tiêu chí nghiệm thu.
9. **Kích hoạt:** chỉ chuyển ACTIVE trong đúng pháp nhân/phạm vi và từ ngày được phép; lưu bằng chứng go-live.
10. **Theo dõi:** rà soát nguồn, ngày hiệu lực, thay đổi sản phẩm và kết quả kiểm soát; mở lại khi có sự kiện mới.

Nếu nguồn chưa đủ hoặc người xác nhận chưa có, **giữ trạng thái chờ** và ghi rõ việc nào chưa được phép chốt. Không dùng deadline dự án làm lý do bỏ qua bước xác minh.

## 9. Phân tích tác động trước khi đưa ngoại lệ vào ERP

Một ngoại lệ quốc gia có thể ảnh hưởng nhiều hơn một phân hệ. Ví dụ thay đổi trường dữ liệu hóa đơn có thể kéo theo tích hợp, master data, quy tắc matching, lưu trữ, báo cáo thuế, phân quyền và chuyển đổi chứng từ. Cần đánh giá end-to-end.

### 9.1. Các miền tác động

| Miền | Câu hỏi phân tích |
|---|---|
| **Quy trình nghiệp vụ** | Bước nào thêm/bớt, ai thực hiện, ngoại lệ nào cần xử lý, quy trình toàn cầu có còn dùng được không? |
| **Kế toán và thuế** | Thời điểm ghi nhận, mã thuế, định khoản, kỳ, báo cáo, đối chiếu và điều chỉnh có thay đổi không? |
| **Dữ liệu chủ** | Pháp nhân, mã số, nhà cung cấp, khách hàng, mã hàng, địa chỉ, tiền tệ hoặc trường bắt buộc nào cần bổ sung? |
| **Dữ liệu giao dịch** | Chứng từ cũ/mới, ngày hiệu lực, phiên bản rule, trạng thái mở và lịch sử phải giữ thế nào? |
| **Tích hợp** | API/file/schema, bên gửi/nhận, chữ ký, xác thực, retry, mapping và SLA có thay đổi không? |
| **Bảo mật và riêng tư** | Dữ liệu nào được truyền/lưu ở đâu, ai truy cập, retention, consent/legal basis hoặc kiểm soát nào cần chuyên gia xác nhận? |
| **Báo cáo và kiểm toán** | Báo cáo pháp định/quản trị, audit trail, bản lưu, định dạng xuất và truy vết cần cập nhật không? |
| **Nền tảng và license** | Edition/module/localization/add-on nào hỗ trợ; có phụ thuộc nhà cung cấp hoặc phiên bản không? |
| **Con người và tổ chức** | Ai cần đào tạo, ai xác nhận, SOP và trách nhiệm của shared service thay đổi ra sao? |
| **Tiến độ và chi phí** | Mốc thiết kế, build, SIT/UAT, migration, go-live, license, vận hành và chi phí đối tác bị ảnh hưởng thế nào? |

### 9.2. Xác định hệ quả nếu không triển khai

Không phải ngoại lệ nào cũng có mức độ rủi ro như nhau. Ghi rõ:

- **Không làm gì xảy ra?** Vi phạm nghĩa vụ, sai báo cáo, chậm thanh toán, mất dữ liệu, lỗi vận hành hay chỉ bất tiện giao diện?
- **Ai chịu ảnh hưởng?** Pháp nhân, khách hàng, nhà cung cấp, người lao động, cơ quan quản lý hoặc tập đoàn?
- **Khi nào rủi ro bắt đầu?** Từ ngày hiệu lực, ngày giao dịch, ngày go-live hay khi đạt ngưỡng?
- **Có biện pháp tạm thời hợp lệ không?** Ai thực hiện, kiểm tra độc lập, thời hạn kết thúc và cách đối soát?
- **Điều kiện chặn go-live là gì?** Nêu rõ nếu không đạt thì phải dừng pháp nhân, phân hệ hay toàn bộ wave.

### 9.3. Phân loại quyết định kỹ thuật

| Phương án | Khi phù hợp | Điều phải chứng minh |
|---|---|---|
| **Global template đáp ứng** | Không cần khác biệt, yêu cầu được đáp ứng bằng thiết kế chung. | Kịch bản và bằng chứng theo đúng phạm vi pháp nhân. |
| **Configuration/local parameter** | Sản phẩm hỗ trợ cấu hình theo country/company/ledger hoặc rule tương ứng. | Cấu hình, quyền, thứ tự ưu tiên, test và ảnh hưởng upgrade. |
| **Process/SOP change** | Cách vận hành cần điều chỉnh nhưng vẫn đạt nghĩa vụ và kiểm soát. | Chủ quy trình đồng thuận, SOP, đào tạo và UAT. |
| **Extension** | Cần phát triển thêm; đánh giá API, bảo mật, upgrade, support và TCO. | Kiến trúc, bảo mật, code owner, regression, TCO và support. |
| **External service/system** | Cần tích hợp cổng hóa đơn, ngân hàng, báo cáo hoặc hệ thống địa phương; xác định system of record. | System of record, interface, idempotency, reconciliation, SLA và exit plan. |
| **Manual control tạm thời** | Chỉ dùng trong thời gian chuyển tiếp được phép và có rủi ro được chấp nhận. | Owner, maker-checker, log, thời hạn, khối lượng tối đa và kế hoạch kết thúc. |

Không được dùng **manual workaround** lâu dài cho yêu cầu bắt buộc mà không có phê duyệt rủi ro, bằng chứng kiểm soát và thời hạn. “Đang xử lý bằng Excel” không phải thiết kế đã đóng.

## 10. Giải quyết xung đột giữa global template và yêu cầu địa phương

Mục tiêu của rollout đa quốc gia thường là chuẩn hóa tối đa nhưng vẫn tuân thủ và vận hành được tại từng nơi. Cần phân định **phần lõi toàn cầu** và **phần được phép khác biệt** bằng nguyên tắc đã được cấp quản trị phê duyệt.

### 10.1. Nguyên tắc quyết định

1. **Bảo vệ nghĩa vụ bắt buộc:** yêu cầu pháp lý, kế toán, thuế, bảo mật và hợp đồng không thể bị loại chỉ vì global template chưa hỗ trợ.
2. **Giữ chuẩn toàn cầu khi có thể:** nếu cùng một kết quả có thể đạt bằng quy trình chung và cấu hình được phép, không tạo ngoại lệ chỉ vì thói quen.
3. **Ngoại lệ phải có phạm vi:** nêu pháp nhân, loại giao dịch, ngày hiệu lực, hệ thống và vai trò áp dụng; tránh tạo rule toàn quốc khi chỉ một đơn vị cần.
4. **Không làm suy yếu kiểm soát:** local deviation phải giữ hoặc tăng kiểm soát tương đương, có xác nhận của chủ kiểm soát.
5. **Tính đến vòng đời:** đánh giá nâng cấp, mở rộng thêm pháp nhân, báo cáo hợp nhất và khả năng gỡ ngoại lệ khi không còn cần.
6. **Quyết định có thời hạn rà soát:** các ngoại lệ do hệ thống cũ, hợp đồng chuyển tiếp hoặc workaround cần ngày xem xét lại và điều kiện kết thúc.

### 10.2. Ma trận quyết định

| Loại yêu cầu | Hướng xử lý mặc định để đánh giá | Cấp xác nhận cần có |
|---|---|---|
| Nghĩa vụ pháp lý đã xác minh và áp dụng | Phải đáp ứng trong phạm vi; chọn cách triển khai khả thi và hợp lệ. | Legal/Tax/Finance chuyên môn + Country Owner + Design Authority. |
| Chính sách tập đoàn nghiêm hơn yêu cầu địa phương | Áp dụng chính sách tập đoàn nếu không xung đột với quy định địa phương. | Global Policy Owner và Country/Entity Owner. |
| Khác biệt do hợp đồng cụ thể | Xử lý theo hợp đồng và phạm vi đối tác; tránh mở rộng thành rule cho mọi giao dịch. | Contract Owner/Legal và Process Owner. |
| Thói quen địa phương không có giá trị bắt buộc | Đánh giá đổi quy trình, đào tạo hoặc báo cáo chuẩn. | Local Process Owner và Global Process Owner. |
| Giới hạn nền tảng | Fit-gap, cân nhắc cấu hình, extension, hệ thống ngoài hoặc thay đổi lộ trình. | Solution Architect, Product Owner, Process Owner và cấp đầu tư. |
| Chưa đủ nguồn/bằng chứng | Giữ pending, xác minh và không gắn nhãn tuân thủ đã đạt. | Source Reviewer và Country Owner. |

### 10.3. Khi hai nguồn yêu cầu mâu thuẫn

Không tự dùng quy tắc “nguồn mới hơn luôn thắng” hoặc “global policy luôn ưu tiên”. Cần:

- Kiểm tra phạm vi chủ thể, giao dịch, thời gian và thẩm quyền của từng nguồn.
- Xác định một nguồn có sửa đổi/thay thế nguồn kia hay chỉ điều chỉnh một trường hợp.
- Đánh giá thứ tự ưu tiên theo pháp luật, hợp đồng và chính sách nội bộ đã được pháp chế xác nhận.
- Lập decision memo nêu lựa chọn, giả định, rủi ro và người có thẩm quyền ký.
- Nếu chưa giải quyết được, giữ trạng thái **CONFLICT/UNDER_REVIEW**, escalations và xác định biện pháp tạm thời hợp lệ.

## 11. Ví dụ exception register cho một chương trình nhiều pháp nhân

**Các dòng dưới đây hoàn toàn minh họa cấu trúc dữ liệu, không mô tả nghĩa vụ pháp luật cụ thể của quốc gia nào.** Tên quốc gia và nguồn được ký hiệu giả định; khi áp dụng thật phải thay bằng nguồn có thẩm quyền và người xác nhận thực tế.

| Exception ID | Quốc gia/pháp nhân | Yêu cầu và nguồn | Ngày hiệu lực | Người xác nhận | Trạng thái/giải pháp |
|---|---|---|---|---|---|
| **EX-CTRY-A-001** | Quốc gia A / LE-A01 | Mẫu chứng từ mua phải có nhóm trường địa phương; nguồn giả định SRC-A-01, mục 4. | 01/01/2028; chuyển tiếp cần xác minh. | Legal Reviewer A + Finance Controller A. | **UNDER_REVIEW**; kiểm tra localization và lưu trữ. |
| **EX-CTRY-A-002** | Quốc gia A / LE-A01, LE-A02 | Báo cáo thuế theo lịch và cấu trúc được xác nhận; nguồn giả định SRC-A-02. | Theo kỳ bắt đầu 01/04/2028. | Tax Owner A. | **DESIGN_APPROVED**; mapping dữ liệu và test report. |
| **EX-CTRY-B-001** | Quốc gia B / LE-B01 | Quy tắc lưu trữ/chuyển dữ liệu theo nguồn giả định SRC-B-03. | Ngày hiệu lực cần xác nhận. | Data Protection Owner B + Legal B. | **SOURCE_PENDING**; chưa kết luận vị trí lưu trữ. |
| **EX-GROUP-001** | Tất cả pháp nhân | Chính sách tập đoàn yêu cầu maker-checker khi sửa tài khoản nhà cung cấp. | 01/01/2027 theo phiên bản chính sách giả định. | Global Control Owner. | **ACTIVE**; kiểm thử SoD và audit trail. |
| **EX-CONTRACT-001** | LE-A01 / một nhóm nhà cung cấp | Hợp đồng yêu cầu định dạng đối chiếu riêng; nguồn là phụ lục hợp đồng giả định. | Theo thời hạn từng hợp đồng. | Contract Owner + Procurement. | **IMPLEMENTING**; không áp dụng cho toàn quốc. |

### 11.1. Ví dụ một dòng chi tiết

| Trường | Giá trị minh họa |
|---|---|
| Exception ID | **EX-CTRY-A-001** |
| Title | Trường địa phương trên chứng từ mua |
| Requirement Type | **LOCAL_REGULATORY** |
| Jurisdiction / Entity | **Country A / LE-A01** |
| Process | **P2P – Supplier Invoice** |
| Source ID | **SRC-A-01** |
| Source Reference | Văn bản giả định, mục 4; chưa phải nguồn thực tế |
| Issue Date / Effective From | 15/10/2027 / 01/01/2028 (giả định) |
| Transition | Cần chuyên gia xác nhận giao dịch/hợp đồng đang mở |
| Business Owner | AP Process Owner A |
| Source Reviewer | Legal Reviewer A |
| Internal Confirmer | Finance Controller A |
| Approver | Country Design Authority theo điều lệ giả định |
| Solution Decision | Cần xác minh localization chuẩn trước; chưa chọn extension |
| Evidence | Source memo, config test, SIT/UAT test ID (đang chờ) |
| Status | **UNDER_REVIEW** |
| Next Review | Trước design sign-off và trước ngày hiệu lực |

### 11.2. Mẫu cột có thể đưa vào bảng tính

~~~text
Exception_ID
Title
Country_Jurisdiction
Legal_Entity
Site_or_Business_Unit
Process_ID
System_Module
Requirement_Type
Requirement_ID
Source_ID
Source_Type
Source_Title_Reference
Source_URL_or_Repository
Relevant_Clause
Issue_Date
Publication_Date
Effective_From
Effective_To
Transition_Rule
Internal_Adoption_Date
Last_Verified_Date
Next_Review_Date
Business_Owner
Source_Reviewer
Internal_Confirmer
Approver
Implementing_Owner
Decision
Affected_Configuration
Evidence_IDs
Test_IDs
Risk_Priority
Status
Version
Supersedes
Change_Reason
Approved_At
~~~

Nếu một ngoại lệ có **nhiều nguồn**, có thể tách bảng Exception và bảng Exception_Source (mỗi dòng một nguồn) để quản lý ngày hiệu lực và trạng thái xác minh độc lập. Một nguồn sửa đổi có thể chỉ tác động một phần yêu cầu; tách quan hệ giúp không vô tình vô hiệu hóa tất cả căn cứ còn lại.

## 12. Quản lý ngoại lệ theo wave và rollout nhiều pháp nhân

Rollout theo wave tạo ra rủi ro: một ngoại lệ đã xử lý cho pháp nhân đầu tiên bị hiểu nhầm là đã xử lý cho toàn quốc hoặc toàn tập đoàn. Cần quản lý **phạm vi thiết kế, cấu hình, kiểm thử và ngày kích hoạt** theo từng pháp nhân.

### 12.1. Ma trận phạm vi triển khai

| Exception ID | Quốc gia | Pháp nhân | Wave | Ngày go-live | Ngày hiệu lực yêu cầu | Bằng chứng theo pháp nhân |
|---|---|---|---|---|---|---|
| EX-CTRY-A-001 | A | LE-A01 | Wave 1 | 01/03/2028 (giả định) | 01/01/2028 | UAT-A01, approval A01 |
| EX-CTRY-A-001 | A | LE-A02 | Wave 2 | 01/05/2028 (giả định) | 01/01/2028 | UAT-A02, approval A02 |
| EX-CTRY-B-001 | B | LE-B01 | Wave 3 | Chưa chốt | Chưa xác minh | Chưa đủ bằng chứng |

Một yêu cầu có thể dùng **cấu hình chung** nhưng vẫn cần UAT và xác nhận riêng nếu dữ liệu, vai trò, hợp đồng hoặc quy trình của pháp nhân khác nhau. Không tái sử dụng chữ ký của LE-A01 để nghiệm thu LE-A02 nếu người ký không có thẩm quyền cho đơn vị thứ hai.

### 12.2. Cổng sẵn sàng cho từng wave

Trước khi đưa pháp nhân vào vận hành, xác nhận:

- Register đã xác định tất cả ngoại lệ áp dụng cho pháp nhân và **không còn yêu cầu trọng yếu ở trạng thái nguồn chưa xác minh**.
- Nguồn, ngày hiệu lực, người xác nhận và quyết định thiết kế còn hiệu lực tại ngày go-live.
- Localization, cấu hình, mẫu chứng từ, báo cáo và tích hợp đã được kiểm thử theo dữ liệu/role của pháp nhân.
- Dữ liệu chủ, mapping, số dư và chứng từ mở được migration và đối soát; có cách xử lý giao dịch qua ngày chuyển đổi.
- Người dùng, đội hỗ trợ, quy trình ngoại lệ và hướng dẫn địa phương đã sẵn sàng.
- Các điều kiện chặn, rủi ro còn lại và biện pháp tạm thời được cấp có thẩm quyền chấp nhận theo quy định.

### 12.3. Country template và entity delta

Nên phân tách:

- **Global baseline:** quy trình, dữ liệu, kiểm soát và kiến trúc chung của tập đoàn.
- **Country pack:** yêu cầu chung của quốc gia đã xác minh, localization, ngôn ngữ, tiền tệ, báo cáo và tích hợp địa phương.
- **Entity delta:** khác biệt của từng pháp nhân do giấy phép, loại hình, hoạt động, hợp đồng, kho hoặc chính sách nội bộ.
- **Wave activation:** ngày cấu hình/đào tạo/kiểm thử và ngày bắt đầu vận hành tại từng pháp nhân.

Nếu không tách các lớp, một thay đổi cho một pháp nhân có thể làm phát sinh tùy chỉnh toàn cầu không cần thiết hoặc một yêu cầu quốc gia bị bỏ sót ở wave sau.

## 13. Tích hợp với ERP, localization và dữ liệu

### 13.1. Kiểm tra khả năng localization trên đúng edition

Khi đánh giá tính năng địa phương, ghi **sản phẩm, edition, release/build, module, quốc gia, license và điều kiện cấu hình**. Một trang tài liệu mô tả localization chưa chứng minh tenant triển khai đã bật, đã mua license hoặc có thể xử lý đúng loại giao dịch của pháp nhân.

Với mỗi ngoại lệ, phân loại phương án:

| Phân loại | Nội dung cần chứng minh |
|---|---|
| **Native localization** | Chức năng chuẩn hỗ trợ đúng yêu cầu, quốc gia, edition và release. |
| **Configuration** | Cần bật hoặc cấu hình tham số/workflow, có owner và test. |
| **Extension** | Cần phát triển thêm; đánh giá API, bảo mật, upgrade, support và TCO. |
| **External service/system** | Cần tích hợp cổng hóa đơn, ngân hàng, báo cáo hoặc hệ thống địa phương; xác định system of record. |
| **Manual control tạm thời** | Có phê duyệt, maker-checker, log, thời hạn, giới hạn khối lượng và exit plan. |
| **Not applicable** | Có căn cứ chứng minh phạm vi không áp dụng và người có thẩm quyền xác nhận. |

### 13.2. Dữ liệu chủ và dữ liệu giao dịch

Ngoại lệ có thể làm thay đổi:

- **Master data:** mã số pháp lý/thuế, địa chỉ, mã đơn vị, tài khoản ngân hàng, mã thuế, tiền tệ, điều khoản thanh toán, mã hàng và đơn vị tính.
- **Transactional data:** số chứng từ, ngày, loại hóa đơn, mã thuế, nội dung bắt buộc, tham chiếu hợp đồng, trạng thái và lịch sử.
- **Reference data:** danh mục loại chứng từ, mã cơ quan, mã địa bàn, loại báo cáo, trạng thái tuân thủ.
- **Reporting data:** cấu trúc báo cáo, nhóm chỉ tiêu, kỳ, tiền tệ, cách tổng hợp và đối chiếu.

Phải xác định nguồn chủ, quy tắc tạo/sửa, người duyệt, mapping, lịch đồng bộ và cách xử lý dữ liệu lịch sử. Nếu thay mã hoặc cấu trúc trường, cần đánh giá tác động đến **migration, archive, BI, API, đối tác và báo cáo hợp nhất**.

### 13.3. Quy tắc ngày hiệu lực trong dữ liệu

Nếu một quy tắc mới áp dụng từ ngày T, giao dịch trước và sau T có thể phải được xử lý khác nhau. Cần xác định:

- Ghi lại **rule version** hoặc cách xác định phiên bản theo ngày giao dịch.
- Cách xử lý chứng từ điều chỉnh cho giao dịch cũ phát sinh sau T.
- Có cần lưu bản gốc và bản đã chuyển đổi hay không.
- Dữ liệu lịch sử dùng rule cũ có phải tính lại hay chỉ áp dụng cho giao dịch mới?
- Báo cáo kỳ chứa giao dịch ở hai phiên bản quy tắc sẽ tổng hợp và giải trình ra sao?

Không cập nhật master data theo quy tắc mới rồi ghi đè dữ liệu lịch sử nếu điều đó làm mất khả năng tái lập báo cáo cũ.

## 14. Kiểm thử và nghiệm thu từng ngoại lệ

Mỗi exception ID cần được chuyển thành một hoặc nhiều **requirement/test ID**. Một dòng register không có bằng chứng test hoặc lý do không cần test sẽ khó chứng minh đã đóng.

### 14.1. Các lớp kiểm thử

| Lớp | Mục tiêu | Ví dụ |
|---|---|---|
| **Source/Policy validation** | Xác nhận cách diễn giải và phạm vi yêu cầu trước cấu hình. | Chuyên gia xác nhận điều khoản và ngày hiệu lực. |
| **Configuration/Unit test** | Xác minh tham số hoặc logic địa phương. | Mã thuế, rule ngày, trường bắt buộc theo pháp nhân. |
| **SIT** | Kiểm thử tích hợp giữa ERP và hệ thống địa phương. | ERP gửi chứng từ, cổng ngoài phản hồi, lỗi và retry. |
| **UAT** | Chủ quy trình xác nhận kịch bản thực tế và ngoại lệ. | AP xử lý hóa đơn, Tax Owner kiểm dữ liệu, Finance ký báo cáo. |
| **Migration/Reconciliation** | Bảo toàn dữ liệu, chứng từ mở và số dư. | So sánh số lượng, giá trị, kỳ và trường bắt buộc nguồn–đích. |
| **Cutover/Operational readiness** | Đảm bảo ngày hiệu lực và ngày go-live không tạo khoảng trống. | Quy trình tạm thời, người trực, đối tác, hướng dẫn và escalation. |
| **Post-go-live monitoring** | Theo dõi lỗi và thay đổi nguồn. | Báo cáo giao dịch bị từ chối, ngoại lệ chưa xử lý, nguồn sắp thay đổi. |

### 14.2. Tiêu chí nghiệm thu

Một ngoại lệ có thể được coi là **ACCEPTED/ACTIVE** khi:

1. Nguồn và phạm vi đã được xác minh; ngày hiệu lực và điều khoản chuyển tiếp đã rõ.
2. Người xác nhận nội bộ và cấp phê duyệt đã được ghi nhận đúng thẩm quyền.
3. Phương án xử lý được triển khai đúng phạm vi pháp nhân/quốc gia và có version.
4. Test case bao phủ luồng chuẩn, trường hợp biên, negative test và tích hợp có liên quan đã đạt.
5. Dữ liệu và báo cáo được đối soát; không còn chênh lệch trọng yếu chưa có quyết định.
6. SOP, đào tạo, vận hành, hỗ trợ và cách cập nhật nguồn đã sẵn sàng.
7. Rủi ro còn lại, biện pháp bù đắp, người chịu trách nhiệm và thời hạn được phê duyệt nếu được phép.

**Chữ ký xác nhận nguồn** không thay thế **nghiệm thu kỹ thuật**; nghiệm thu UAT cũng không thay thế việc xác minh yêu cầu pháp lý. Cần lưu đủ các lớp bằng chứng.

### 14.3. Ví dụ test traceability

| Liên kết | Ví dụ minh họa |
|---|---|
| Source | SRC-A-01, mục 4, hiệu lực 01/01/2028 (giả định). |
| Exception | EX-CTRY-A-001. |
| Requirement | REQ-AP-021 – trường địa phương bắt buộc trong phạm vi đã xác nhận. |
| Design | DES-AP-LOCAL-003 – thiết kế mapping và validation. |
| Configuration | CFG-LE-A01-AP-04. |
| SIT | SIT-AP-114 – dữ liệu thiếu trường bị từ chối/đưa vào exception. |
| UAT | UAT-AP-031 – AP và Tax Owner xác nhận kết quả. |
| Approval | DEC-CTRY-A-009 – quyết định thiết kế được ký. |
| Release | REL-WAVE1-2028-03 – phiên bản triển khai cho LE-A01. |

Các mã trên chỉ là ví dụ. Khi áp dụng, mọi liên kết phải trỏ đến hồ sơ thực tế và phiên bản được kiểm soát.

## 15. Quản lý thay đổi nguồn sau khi đã go-live

Ngoại lệ không kết thúc khi triển khai xong. Nguồn có thể được sửa đổi/thay thế, hợp đồng gia hạn, phạm vi pháp nhân thay đổi hoặc sản phẩm ERP phát hành phiên bản mới. Cần chuyển register thành **cơ chế theo dõi vòng đời**.

### 15.1. Sự kiện kích hoạt rà soát

- Văn bản/quy định mới được ban hành, sửa đổi, thay thế hoặc có hướng dẫn chính thức.
- Cơ quan quản lý công bố lịch, biểu mẫu hoặc cách triển khai mới.
- Chính sách tập đoàn được sửa đổi hoặc một pháp nhân được thành lập/sáp nhập/chuyển loại hình.
- Hợp đồng, dịch vụ ngân hàng, cổng hóa đơn hoặc nhà cung cấp tích hợp thay đổi.
- ERP release, license, localization hoặc API bị thay đổi/ngừng hỗ trợ.
- Kiểm toán, sự cố, khiếu nại hoặc UAT/production phát hiện rule hiện tại không đáp ứng.
- Ngày hiệu lực hoặc thời kỳ chuyển tiếp sắp đến.

### 15.2. Lịch rà soát

Lịch rà soát có thể dựa trên **mức rủi ro**:

| Mức rủi ro | Cơ chế theo dõi gợi ý |
|---|---|
| **Critical** – nghĩa vụ pháp lý/thuế trọng yếu, có hạn hiệu lực gần | Theo dõi sự kiện thay đổi liên tục qua nguồn phù hợp; xác nhận ngay khi có thông tin mới. |
| **High** – tác động tài chính, dữ liệu nhạy cảm hoặc nhiều pháp nhân | Rà soát theo lịch ngắn hơn và trước mỗi wave/close quan trọng. |
| **Medium** – tác động quy trình/báo cáo có biện pháp kiểm soát | Rà soát định kỳ theo quý hoặc trước mốc release/rollout phù hợp. |
| **Low** – tiện ích hoặc khác biệt không ảnh hưởng kiểm soát trọng yếu | Rà soát theo phiên bản quy trình hoặc kế hoạch cải tiến. |

Tần suất cụ thể phải được Country Owner và chủ chuyên môn phê duyệt; bảng trên chỉ là gợi ý quản trị. **Rà soát định kỳ không thay thế theo dõi sự kiện** đối với nguồn có thay đổi bất ngờ hoặc ngày hiệu lực gần.

### 15.3. Quy trình thay đổi

1. Nhận thông tin mới và tạo change event gắn với Source ID/Exception ID.
2. Xác minh nguồn, ngày ban hành/hiệu lực, phạm vi và điều khoản chuyển tiếp.
3. So sánh nội dung cũ/mới; xác định yêu cầu nào bị thêm, sửa, hết hiệu lực hoặc chỉ thay hướng dẫn.
4. Đánh giá ảnh hưởng theo quốc gia, pháp nhân, quy trình, dữ liệu, báo cáo, ERP release, hợp đồng và wave.
5. Quyết định ưu tiên, giải pháp tạm thời hợp lệ, chi phí, kế hoạch và điều kiện chặn.
6. Cập nhật version, owner, confirmer, approval, test và ngày triển khai.
7. Thực hiện SIT/UAT/regression, thông báo và đào tạo.
8. Kích hoạt đúng ngày; theo dõi lỗi, đối soát và lưu bằng chứng; đánh dấu bản cũ **SUPERSEDED**.

Không xóa bản cũ hoặc sửa Effective From của lịch sử để che đi việc doanh nghiệp nhận thông tin muộn. Lịch sử phải cho phép kiểm toán biết **đã biết gì vào thời điểm nào và đã hành động ra sao**.

## 16. Chỉ số quản trị danh sách ngoại lệ

| Chỉ số | Cách tính/ý nghĩa | Cách sử dụng |
|---|---|---|
| **Source coverage** | Tỷ lệ ngoại lệ đang hoạt động có nguồn và tham chiếu đầy đủ. | Tìm các dòng dựa trên nhận định chưa có căn cứ. |
| **Confirmation coverage** | Tỷ lệ ngoại lệ cần xác nhận đã có người nội bộ đúng thẩm quyền xác nhận. | Theo dõi trách nhiệm theo quốc gia/pháp nhân. |
| **Effective-date readiness** | Tỷ lệ ngoại lệ có ngày hiệu lực và kế hoạch triển khai/test trước hạn. | Phát hiện nguy cơ go-live trễ so với nghĩa vụ. |
| **Open critical exceptions** | Số ngoại lệ critical chưa qua thiết kế/test/acceptance. | Đầu vào cho steering và quyết định wave. |
| **Overdue review** | Số dòng quá ngày review hoặc quá hạn xác minh nguồn. | Chỉ định owner và escalations. |
| **Change response time** | Thời gian từ khi phát hiện nguồn mới đến khi có đánh giá tác động/decision. | Đo khả năng phản ứng, không chỉ số lượng cập nhật. |
| **Test pass by entity** | Tỷ lệ test ngoại lệ đạt theo từng pháp nhân. | Tránh coi một wave đã test là mọi pháp nhân đã đạt. |
| **Manual workaround aging** | Số ngày/khối lượng ngoại lệ còn xử lý thủ công. | Theo dõi nguy cơ workaround trở thành quy trình lâu dài. |

Không chỉ đo **số lượng ngoại lệ**: một chương trình ít dòng có thể đang bỏ sót yêu cầu; chương trình nhiều dòng có thể đã phân tách nguồn và phạm vi tốt. Đánh giá cả chất lượng nguồn, độ phủ, bằng chứng, thời gian phản ứng và lỗi thực tế.

## 17. Những lỗi thường gặp khi lập danh sách ngoại lệ

| Lỗi | Hệ quả | Cách phòng ngừa |
|---|---|---|
| Ghi “quy định địa phương” mà không có nguồn | Không kiểm tra được nghĩa vụ hoặc ngày hiệu lực. | Lưu Source ID, điều khoản, URL/bản gốc, ngày và reviewer. |
| Chỉ ghi quốc gia, không ghi pháp nhân/loại giao dịch | Áp dụng sai phạm vi hoặc bỏ sót pháp nhân. | Ghi entity, vai trò giao dịch, process, site và điều kiện. |
| Dùng ngày ban hành làm ngày hiệu lực | Kích hoạt quá sớm hoặc quá muộn. | Tách issue/publication/effective/transition/internal date. |
| Không có người xác nhận nội bộ | Không ai chịu trách nhiệm cách diễn giải và áp dụng. | Chỉ định tên/chức danh, phạm vi và ngày xác nhận. |
| Nhà cung cấp ERP tự xác nhận yêu cầu pháp lý | Nhầm khả năng sản phẩm với nghĩa vụ pháp luật. | Legal/Tax/Finance xác nhận nguồn; IT xác nhận khả năng triển khai. |
| Gộp nhiều nguồn vào một dòng | Không biết nguồn nào thay đổi hoặc hết hiệu lực. | Source register riêng và quan hệ nhiều-nhiều. |
| Coi mọi yêu cầu địa phương là customization | Tăng chi phí, phá global template. | Phân loại legal, policy, contract, operation và preference. |
| Không ghi điều khoản chuyển tiếp | Giao dịch cũ và mới bị áp dụng sai rule. | Lưu transition, transaction date và cách xử lý open items. |
| Ký xác nhận cho một pháp nhân rồi dùng cho tất cả | Thiếu thẩm quyền và thiếu bằng chứng theo wave. | Phê duyệt và UAT theo từng phạm vi áp dụng. |
| Xóa bản cũ khi cập nhật | Mất lịch sử và không kiểm toán được. | Versioning, supersedes, valid time và recorded time. |
| Chỉ cập nhật cấu hình, không cập nhật SOP/đào tạo | Người dùng làm theo quy trình cũ hoặc bảng tính. | Gắn change management và operational readiness vào exception. |
| Đóng ngoại lệ khi chưa test | Không chứng minh được đã đáp ứng. | Điều kiện ACTIVE cần source, approval, test, evidence và owner. |

## 18. Bài thực hành: lập register cho một chương trình ba pháp nhân

**Tình huống hoàn toàn giả định để học phương pháp:** tập đoàn **Northstar** chuẩn bị triển khai ERP cho ba pháp nhân **NS-A01** tại quốc gia A, **NS-B01** tại quốc gia B và **NS-A02** tại quốc gia A. Wave 1 dự kiến go-live **01/04/2028**, Wave 2 **01/07/2028**. Global template dùng quy trình P2P, O2C và R2R chung.

Nhóm workshop nhận được bốn thông tin:

1. Finance của A nói rằng từ **01/01/2028** một báo cáo địa phương cần cấu trúc dữ liệu khác; hiện mới có bản tóm tắt từ tư vấn, chưa có điều/khoản nguồn gốc.
2. Legal của B gửi một đường dẫn tới tài liệu chính thức nhưng chưa xác định văn bản áp dụng cho pháp nhân NS-B01 hay chỉ áp dụng một loại hình chủ thể khác.
3. Global Control Owner xác nhận chính sách tập đoàn yêu cầu **maker-checker** khi sửa tài khoản ngân hàng nhà cung cấp, áp dụng từ **01/01/2027** cho cả ba pháp nhân.
4. Procurement của A01 muốn giữ mẫu Excel cũ vì người dùng quen bố cục, nhưng dữ liệu ERP đã có đủ chỉ tiêu nghiệp vụ.

### Yêu cầu thực hành

- Tạo ít nhất **bốn EX-ID**, phân loại đúng nguồn và trạng thái ban đầu.
- Điền quốc gia, pháp nhân, quy trình, ngày ban hành/hiệu lực hoặc trạng thái **chưa xác minh**, owner và confirmer.
- Chỉ rõ thông tin nào có thể coi là chính sách đã xác nhận, thông tin nào mới là giả thuyết.
- Xác định phương án sơ bộ cho từng dòng (global template, cấu hình, đổi quy trình, extension hoặc chờ xác minh).
- Nêu việc cần hoàn tất trước Wave 1 và Wave 2; xác định điều kiện nào có thể chặn go-live.
- Tạo ít nhất **hai test case** cho một ngoại lệ và một cách theo dõi thay đổi nguồn sau go-live.

### 18.1. Gợi ý tự đối chiếu

| ID gợi ý | Phân loại/trạng thái hợp lý | Việc cần làm tiếp |
|---|---|---|
| **EX-A-REPORT-01** | Nhu cầu báo cáo địa phương; **SOURCE_PENDING/UNDER_REVIEW**, chưa thể khẳng định là nghĩa vụ bắt buộc. | Finance/Tax A tìm nguồn chính thức, điều khoản, ngày hiệu lực; xác định áp dụng NS-A01 và NS-A02 hay chỉ một pháp nhân. |
| **EX-B-SCOPE-01** | Nguồn chính thức đã được gửi nhưng phạm vi chủ thể chưa rõ; **UNDER_REVIEW**. | Legal B xác nhận loại hình chủ thể, vai trò giao dịch và phạm vi NS-B01. |
| **EX-GROUP-CTRL-01** | Chính sách tập đoàn đã xác nhận; nguồn là phiên bản chính sách và quyết định Global Control Owner. | Xác nhận hiệu lực nội bộ 01/01/2027, mapping role, SoD test trên cả ba pháp nhân. |
| **EX-A-UX-01** | Sở thích/bố cục báo cáo, chưa có nghĩa vụ; có thể xử lý bằng chuẩn hóa hoặc cấu hình mẫu nếu đáng giá. | Process Owner A đánh giá lợi ích, không gắn nhãn Legal. |

**Wave 1** không được tuyên bố hoàn tất ngoại lệ báo cáo A khi nguồn và phạm vi còn chưa rõ nếu yêu cầu đó có thể có hiệu lực trước 01/04/2028. Phải có quyết định từ Finance/Tax/Legal và kế hoạch triển khai đủ sớm; nếu không, escalate tác động và xem xét điều kiện chặn. **Wave 2** cần xác nhận riêng rằng NS-A02 dùng cùng rule và cấu hình, không chỉ tái sử dụng chữ ký của NS-A01.

Với maker-checker, test âm tính: người tạo yêu cầu sửa tài khoản không thể tự duyệt; test dương tính: người duyệt độc lập hợp lệ, log lưu trước/sau và giao dịch thanh toán sử dụng đúng tài khoản đã xác minh. Với nguồn mới, lưu source version, ngày phát hiện, người đánh giá và quyết định có cần cập nhật cấu hình/test hay không.

## 19. Checklist trước khi phê duyệt và kích hoạt một ngoại lệ

- [ ] Có **Exception ID** ổn định, mô tả rõ vấn đề, quy trình và kết quả cần đạt.
- [ ] Đã ghi quốc gia/jurisdiction, pháp nhân, địa điểm, vai trò trong giao dịch, loại giao dịch và điều kiện áp dụng.
- [ ] Đã phân loại đúng Legal/Tax/Accounting/Group Policy/Contract/Operational/Product/Preference.
- [ ] Nguồn có tiêu đề, số/ký hiệu, điều khoản, cơ quan ban hành, URL/bản lưu và phiên bản có thể kiểm tra.
- [ ] Đã phân biệt **Issue/Publication Date**, **Effective From/To**, transition, internal adoption và transaction date.
- [ ] Có ngày xác minh gần nhất, ngày review tiếp theo hoặc trigger theo dõi thay đổi.
- [ ] Có Business Owner, Source Reviewer, Internal Confirmer, Approver và Implementing Owner đúng vai trò/thẩm quyền.
- [ ] Nguồn mâu thuẫn hoặc phạm vi chưa rõ được giữ trạng thái chờ và escalated; không suy đoán thành yêu cầu bắt buộc.
- [ ] Đã phân tích tác động quy trình, dữ liệu, kế toán/thuế, bảo mật, tích hợp, báo cáo, license, chi phí và tiến độ.
- [ ] Đã đánh giá global template trước khi chọn local configuration, extension hoặc external system.
- [ ] Có quyết định, điều kiện, rủi ro còn lại, phiên bản thiết kế và liên kết SOW/CR/backlog.
- [ ] Có test SIT/UAT, bằng chứng, người nghiệm thu và xác nhận theo đúng pháp nhân/wave.
- [ ] Ngày go-live phù hợp ngày hiệu lực; có biện pháp tạm thời hợp lệ nếu chưa sẵn sàng.
- [ ] Lịch sử phiên bản, supersedes, thay đổi nguồn và ngày biết thông tin được bảo toàn.
- [ ] Có owner theo dõi sau go-live, SLA xử lý, chỉ số và điều kiện mở lại quyết định.

**Kết luận:** danh sách ngoại lệ quốc gia có giá trị khi mỗi dòng trả lời được **yêu cầu nào áp dụng, dựa trên nguồn nào, cho pháp nhân và giao dịch nào, có hiệu lực từ khi nào, ai xác nhận và bằng chứng triển khai ở đâu**. Quản lý chặt các trường này giúp chương trình ERP giữ được global template, đáp ứng khác biệt địa phương, triển khai theo wave đúng thời điểm và duy trì khả năng giải trình sau go-live.
