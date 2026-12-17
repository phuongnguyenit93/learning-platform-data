# Ghi quyết định, chủ sở hữu và bằng chứng chấp thuận gap trong triển khai ERP

## Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

1. Phân biệt **gap được phát hiện**, **phương án xử lý gap**, **quyết định được duyệt**, **gap tồn đọng được chấp nhận** và **gap đã đóng bằng chứng nghiệm thu**.
2. Xây dựng sổ theo dõi fit-gap có mã định danh, nguồn yêu cầu, độ ưu tiên, tác động liên phòng ban, người chịu trách nhiệm và lịch sử quyết định.
3. Xác định đúng **chủ sở hữu nghiệp vụ**, **người chịu trách nhiệm giao giải pháp**, **chủ rủi ro/kiểm soát** và **người có thẩm quyền phê duyệt**.
4. Lập hồ sơ phương án xử lý với bằng chứng so sánh chức năng chuẩn, cấu hình, ứng dụng bổ sung, tùy chỉnh, thay đổi quy trình và phương án chấp nhận ngoại lệ.
5. Thu thập bằng chứng chấp thuận đủ để biết **ai đồng ý, đồng ý điều gì, với điều kiện nào, cho phạm vi và phiên bản nào**.
6. Thiết kế luồng truy vết từ yêu cầu → fit-gap → quyết định → thay đổi/phát triển → SIT/UAT → nghiệm thu, cutover và bàn giao vận hành.
7. Xử lý quyết định có điều kiện, gap quá hạn, thay đổi phương án và tình huống các bên chưa đồng thuận mà không xóa dấu vết lịch sử.

## 1. Vai trò của hồ sơ quyết định trong phân tích fit-gap

**Fit-gap analysis** đối chiếu yêu cầu và quy trình mục tiêu của doanh nghiệp với khả năng đáp ứng **đã được kiểm chứng** của giải pháp ERP trong phạm vi phiên bản, giấy phép và điều kiện triển khai cụ thể.

- **Fit:** giải pháp đáp ứng yêu cầu theo phương án đã chứng minh và được nghiệp vụ chấp nhận.
- **Gap:** còn khác biệt hoặc điều kiện chưa được đáp ứng giữa yêu cầu được xác nhận với khả năng và phương án thực hiện hiện có.
- **Gap resolution:** quyết định và công việc cần thực hiện để xử lý khác biệt.
- **Residual gap:** phần khác biệt còn tồn tại sau phương án được chọn hoặc được giữ lại theo quyết định có thẩm quyền.
- **Gap acceptance:** sự chấp thuận rõ ràng đối với một phương án xử lý hoặc một phần khác biệt còn lại, có phạm vi, rủi ro, điều kiện và bằng chứng.
- **Gap closure:** kết luận gap đã đạt tiêu chí đóng được thống nhất, với kết quả thực thi và kiểm chứng thích hợp.

Một gap không tự biến mất khi workshop kết thúc, khi tư vấn đánh dấu ô màu xanh hoặc khi chủ nghiệp vụ nói “cơ bản ổn”. Cần quyết định đúng thẩm quyền, mô tả đủ chính xác và chứng cứ có thể kiểm tra về sau.

Trong module **ERP_IMPLEMENTATION**, việc ghi nhận quyết định fit-gap có tác động vượt ra ngoài một màn hình chức năng: phương án xử lý có thể thay đổi phạm vi hợp đồng, quy tắc nghiệp vụ, cấu hình, quyền, giao diện tích hợp, quy tắc di chuyển dữ liệu, kịch bản kiểm thử liên phòng ban, phương án cutover và hỗ trợ sau go-live. Vì vậy, sổ fit-gap vừa phục vụ **ra quyết định lựa chọn/thiết kế**, vừa là một nguồn truy vết cho **kiểm soát triển khai và nghiệm thu**.

### Câu hỏi bắt buộc trước khi đóng một gap

1. **Gap là gì?** Yêu cầu nào, tình huống nào, pháp nhân nào và hệ thống nào?
2. **Có bằng chứng không?** Đã thử trên phiên bản nào, bằng dữ liệu nào, kết quả thực tế ra sao?
3. **Chọn cách xử lý nào?** Vì sao chọn và phương án nào bị bác?
4. **Ai quyết định?** Người phê duyệt có quyền đối với thay đổi quy trình, chi phí và rủi ro liên quan không?
5. **Điều gì còn tồn đọng?** Rủi ro, điều kiện, workaround, thời hạn và người xử lý?
6. **Đóng khi nào?** Bài kiểm thử, số liệu đối soát hoặc văn bản chấp nhận nào chứng minh điều kiện đã đạt?

Không có câu trả lời đáng tin cho các câu hỏi này thì trạng thái phù hợp thường là **OPEN, UNDER_REVIEW hoặc PENDING_EVIDENCE**, không phải CLOSED.

## 2. Những loại quyết định liên quan đến gap cần phân biệt

Một “quyết định chấp thuận gap” có thể mang nhiều nghĩa. Nếu dùng một nút “Approve” duy nhất mà không ghi **loại chấp thuận**, dự án có thể vô tình xem việc thông qua phương án thiết kế như đã nghiệm thu tính năng.

| Loại quyết định | Ý nghĩa | Điều **chưa** được suy ra |
|---|---|---|
| **Xác nhận gap** | Các bên thống nhất yêu cầu, khác biệt và mức tác động được mô tả đúng | Chưa chọn giải pháp |
| **Chấp thuận phương án xử lý** | Chọn cấu hình, thay quy trình, add-on, tùy chỉnh hoặc phương án khác | Chưa chứng minh triển khai xong |
| **Chấp thuận thay đổi phạm vi/chi phí** | Thay đường cơ sở theo quy trình change control | Không tự xác nhận kiểm soát nghiệp vụ đạt |
| **Chấp nhận ngoại lệ / residual gap** | Đồng ý giữ khác biệt trong phạm vi, thời hạn và điều kiện cho phép | Không mặc nhiên cho phép vượt kiểm soát bắt buộc |
| **Chấp nhận kết quả kiểm thử** | Nghiệp vụ/kiểm soát xác nhận bằng chứng theo tiêu chí | Chưa tự động là quyết định go-live toàn dự án |
| **Đóng gap** | Đã thỏa định nghĩa đóng và lưu vết chấp thuận | Không có nghĩa lịch sử/giới hạn được xóa |
| **Từ chối hoặc hoãn** | Không chọn phương án, yêu cầu dữ kiện khác hoặc dời phạm vi | Không được ghi như đã giải quyết |

**Ví dụ:** Chủ quy trình chấp thuận thiết kế bổ sung bước duyệt sau khi đổi giá trị đơn mua. Việc này cho phép nhóm dự án triển khai cấu hình đã chọn, nhưng **chưa** chứng minh hệ thống đã chặn đúng người tự duyệt, chạy đúng hạn mức và giữ lịch sử phê duyệt. Các kiểm thử cần được hoàn tất trước khi đóng gap tương ứng.

## 3. Nguồn phát sinh gap và chuẩn hóa trước khi ra quyết định

Một gap nên xuất phát từ **yêu cầu được nhận diện** hoặc kết quả kiểm tra có thể dẫn về yêu cầu; không nên chỉ ghi “ERP thiếu tính năng X” mà không hiểu nghiệp vụ cần gì.

Các nguồn điển hình:

- Quy trình hiện trạng (*as-is*) và quy trình mục tiêu (*to-be*) có khác biệt phải xử lý.
- Workshop fit-gap phát hiện luồng chưa được hỗ trợ hoặc hành vi không trùng quy định.
- Demo, lab hoặc PoC cho thấy một biến thể không đạt.
- Yêu cầu kiểm soát, phân tách nhiệm vụ (*segregation of duties*, SoD) hoặc tuân thủ.
- Phân tích dữ liệu nguồn, mapping, migration rehearsal và đối soát đầu kỳ.
- Đánh giá tích hợp, xử lý retry, khả năng chống trùng hoặc phân quyền xuyên pháp nhân.
- SIT/UAT phát hiện giả định fit ban đầu không còn đúng.

Trước khi mở hồ sơ, ghi rõ **một gap có thể quyết định độc lập**, tránh gộp nhiều yêu cầu có người phê duyệt khác nhau.

**Cần tách ba điều dễ bị nhầm:**

1. **Gap thật:** Tính năng/quy trình đã thử nhưng không đáp ứng yêu cầu có hiệu lực.
2. **Chưa kiểm chứng:** Nhà cung cấp tuyên bố hỗ trợ nhưng chưa có kịch bản hoặc bằng chứng; đánh dấu *UNVERIFIED* cho kết quả thử, chưa kết luận giải pháp đã thất bại.
3. **Defect triển khai:** Chức năng được thiết kế, cấu hình và chấp thuận nhưng phiên bản đang triển khai bị lỗi; quản lý defect, đồng thời cập nhật gap nếu lỗi làm thay đổi phương án/khả năng đáp ứng.

Nếu thiếu dữ liệu hoặc sai quyền thử khiến demo thất bại, cần phân tích nguyên nhân trước khi tuyên bố đó là thiếu năng lực nền tảng. Ngược lại, lời hứa sẽ hỗ trợ trong phiên bản tương lai chưa chứng minh gap đã được giải quyết tại phiên bản triển khai.

## 4. Phân loại gap theo tác động và phạm vi

Để có thẩm quyền, thời hạn và bằng chứng phù hợp, cần phân loại theo **mức tác động**, không chỉ theo số giờ phát triển ước tính.

| Nhóm gap | Ví dụ | Rủi ro khi bỏ qua | Bên cần tham gia |
|---|---|---|---|
| Quy trình | Lệnh mua đổi giá trị sau duyệt không chạy lại workflow | Phê duyệt không còn khớp hồ sơ | Chủ quy trình, kiểm soát nội bộ |
| Tài chính/kế toán | Bút toán hóa đơn ngoại tệ không khớp quy tắc được duyệt | Sai sổ phụ, số dư, báo cáo | Kế toán trưởng, data owner |
| Dữ liệu | Thiếu trường khóa khi chuyển công nợ đang mở | Trùng/thiếu đối tượng, đối soát sai | Chủ dữ liệu, kế toán, migration lead |
| Tích hợp | ERP không chống trùng khi WMS gửi lại sự kiện | Sai tồn, sai giá trị | Integration lead, kho, kế toán |
| Phân quyền | Người dùng thấy chứng từ ngoài pháp nhân | Vi phạm quyền truy cập/kiểm soát | Security, chủ quy trình |
| Phi chức năng | Chậm hơn SLA nghiệp vụ ở tải cao | Trễ xử lý đơn, tăng tồn chờ | Kiến trúc, vận hành, chủ nghiệp vụ |
| Báo cáo | Thiếu chỉ tiêu đối chiếu được yêu cầu | Không xác minh được hoạt động | Business owner, data/report owner |
| Khả năng vận hành | Không có log hoặc cách xử lý bản tin lỗi | Sự cố kéo dài và khó khôi phục | IT operations, chủ hệ thống |

**Lưu ý:** Mức độ nghiêm trọng phải căn cứ vào quy định và tác động thật của doanh nghiệp. Không gán mặc định mọi gap báo cáo là “nhẹ” hoặc mọi tùy chỉnh là “nghiêm trọng”. Một báo cáo đối soát mang tính bắt buộc có thể là điều kiện ngăn nghiệm thu dù phát triển kỹ thuật không phức tạp.

### Gợi ý đánh giá ưu tiên

Chấm theo các chiều có định nghĩa rõ:

- **Mức tác động:** tài chính, khách hàng, pháp lý, tồn kho, vận hành.
- **Khả năng xảy ra và phát hiện:** nếu thiếu kiểm soát, sai sót có dễ xảy ra và dễ nhận biết không?
- **Độ lan rộng:** ảnh hưởng bao nhiêu pháp nhân, phân hệ, vai trò hoặc giao diện?
- **Khả năng khắc phục:** chi phí và thời gian khi phát hiện muộn.
- **Tác động đường găng:** có chặn thiết kế, migration, SIT/UAT, cutover hoặc go-live không?

Dùng ma trận rủi ro đã được tổ chức chấp thuận. **Không cộng điểm rồi bỏ qua điều kiện bắt buộc**: một vi phạm kiểm soát không được miễn trừ theo luật/chính sách phải được xử lý hoặc trình cơ quan có thẩm quyền theo quy định; nhóm triển khai không có quyền tự “accept risk”.

## 5. Ai là chủ sở hữu gap, ai có quyền chấp thuận?

Một tên trong cột “Owner” là chưa đủ. Ít nhất phải phân biệt trách nhiệm với **vấn đề nghiệp vụ**, **triển khai giải pháp**, **kiểm soát rủi ro** và **phê duyệt quyết định**.

| Vai trò | Trách nhiệm | Không tự động được quyền |
|---|---|---|
| **Gap business owner** | Xác nhận yêu cầu, tác động, mức ưu tiên, tiêu chí nghiệp vụ; theo dõi giải quyết tới khi chấp nhận được | Miễn trừ rủi ro an ninh/kế toán ngoài thẩm quyền |
| **Solution owner / delivery owner** | Đề xuất và triển khai giải pháp, cam kết nguồn lực, cung cấp chứng cứ cấu hình/mã | Tự chấp thuận giải pháp của mình thay nghiệp vụ |
| **Risk/control owner** | Xác nhận yêu cầu kiểm soát, mức rủi ro còn lại, điều kiện bù trừ và kiểm tra bằng chứng | Tự cấp thêm ngân sách hay thay mục tiêu kinh doanh |
| **Decision authority** | Phê duyệt lựa chọn trong phạm vi phân quyền, ghi nhận đánh đổi và điều kiện | Phê duyệt ngoài ngưỡng ủy quyền hoặc thay kiểm toán/kiểm soát bắt buộc |
| **PM/PMO / gap register custodian** | Duy trì hồ sơ, lịch họp, theo dõi quá hạn và liên kết thay đổi | Coi “quản lý sổ” là quyền duyệt nội dung |
| **Test/UAT owner** | Xác nhận kịch bản và bằng chứng đáp ứng tiêu chí, defect còn mở | Tự phê duyệt thay đổi chính sách quy trình |
| **Data/integration/security owner** | Đánh giá chất lượng dữ liệu, luồng tích hợp, quyền và hậu quả vận hành | Đồng ý bỏ qua ràng buộc liên phòng ban |

### Ma trận phê duyệt phải theo loại quyết định

Ví dụ tham khảo:

| Tình huống | Người đề xuất/xác minh | Cấp phê duyệt phù hợp cần xác định |
|---|---|---|
| Cấu hình nghiệp vụ trong phạm vi, không đổi ngân sách | Chủ quy trình và Solution owner | Design authority/chủ quy trình theo ủy quyền |
| Đổi quy trình có tác động liên phòng ban | Chủ các quy trình liên quan | Cấp có quyền ban hành/chỉnh chính sách quy trình |
| Add-on có giấy phép và xử lý dữ liệu | Kiến trúc, mua sắm, an toàn thông tin | Chủ ngân sách và cấp duyệt công nghệ/hợp đồng |
| Tùy chỉnh làm tăng chi phí hoặc lịch | PM, kiến trúc, business owner | Change Control Board/Ban chỉ đạo theo ngưỡng |
| Chấp nhận residual gap về kiểm soát | Control owner, business owner, risk owner | Cấp chấp nhận rủi ro được ủy quyền, nếu loại rủi ro đó được phép chấp nhận |
| Đóng gap sau UAT | Business owner và người giữ kiểm soát khi cần | Người được giao quyền xác nhận theo kế hoạch nghiệm thu |

Không có “ma trận phê duyệt ERP” chung cho mọi tổ chức. Trước khi điền người ký, phải dựa vào **điều lệ dự án, chính sách kiểm soát, quy chế ủy quyền, ngưỡng tài chính và quy trình change control** đang có hiệu lực.

**Nguyên tắc:** Một người có thể giữ nhiều vai trò, nhưng không mặc nhiên bỏ qua quy tắc phân tách nhiệm vụ hoặc cơ chế phê duyệt độc lập khi đã được quy định.

## 6. Những phương án xử lý gap cần đặt lên bàn

Sau khi hiểu gap và tác động, đội phân tích nên xét các lựa chọn thực tế thay vì mặc định “viết customization”.

| Phương án | Khi nào phù hợp | Bằng chứng phải có |
|---|---|---|
| **Sử dụng chức năng chuẩn** | ERP đã hỗ trợ mục tiêu theo quy trình/chức năng chuẩn | Demo/lab đúng phiên bản, test biến thể và kiểm soát |
| **Cấu hình chuẩn (configuration)** | Có cơ chế thiết lập rule, workflow, quyền hoặc tham số được hỗ trợ | Bản cấu hình, giới hạn và test trước/sau |
| **Ứng dụng bổ sung (add-on)** | Gói phù hợp có vòng đời riêng, tương thích ERP | Package/license/version, SLA, thử tích hợp và quyền |
| **Tùy chỉnh (customization)** | Nhu cầu cần logic/cấu phần riêng và được duyệt | Thiết kế, mã/extension, test, chủ bảo trì, đánh giá nâng cấp |
| **Điều chỉnh quy trình nghiệp vụ** | Quy trình đích có thể đổi hợp lệ để dùng ERP tốt hơn | Phê duyệt chính sách, tác động tới người dùng/kiểm soát |
| **Workaround có kiểm soát** | Giải pháp tạm cần thiết, được phép, có hạn và kiểm soát bù | Hướng dẫn, owner, log, lịch thay thế và chấp nhận rủi ro |
| **Hoãn phạm vi / triển khai ở wave sau** | Có thể tách phạm vi mà vẫn đáp ứng điều kiện go-live | Kế hoạch wave, ngân sách, phụ thuộc và điều kiện vận hành |
| **Đổi sản phẩm hoặc đối tác** | Gap bắt buộc không thể giải quyết với phương án hiện có | Kết quả PoC, phân tích chi phí/rủi ro và quyết định mua sắm |

Một gap có thể dùng **nhiều lớp**: ERP chuẩn + cấu hình + add-on + API tự phát triển. Ghi tất cả phụ thuộc; không gán “Fit-standard” chỉ vì giao diện cuối cùng trông giống chức năng chuẩn.

### Đặt cổng ràng buộc trước khi tính điểm

Một phương án không đủ điều kiện bắt buộc về an ninh, hạch toán, SoD, chất lượng dữ liệu hay SLA đã được xác nhận thì không trở thành hợp lệ nhờ giá rẻ hoặc triển khai nhanh. Phải đánh dấu **không đạt điều kiện**, sửa cách thực hiện, có bằng chứng thử lại hoặc chuyển cấp ngoại lệ nếu chính sách cho phép.

Sau cổng bắt buộc mới so sánh **TCO, rủi ro, công sức triển khai, khả năng bảo trì, khả năng nâng cấp, chất lượng vận hành và tác động đào tạo**.

## 7. Vòng đời một gap: từ phát hiện đến đóng

Quy trình trạng thái nên đủ chi tiết để phân biệt **chọn phương án**, **triển khai**, **kiểm chứng** và **chấp nhận phần tồn đọng**.

~~~mermaid
flowchart TD
    A["Phát hiện chênh lệch"] --> B["Ghi yêu cầu, phạm vi và bằng chứng"]
    B --> C{"Gap đã được xác nhận?"}
    C -- "Thiếu dữ kiện" --> D["Bổ sung lab/POC, phỏng vấn, bằng chứng"]
    D --> B
    C -- "Có" --> E["Gán owner, phân loại và đánh giá tác động"]
    E --> F["Phân tích phương án và cổng bắt buộc"]
    F --> G{"Có phê duyệt đúng thẩm quyền?"}
    G -- "Chưa / bị bác" --> H["Sửa phương án hoặc chuyển cấp"]
    H --> F
    G -- "Đã duyệt" --> I["Triển khai, change control, cập nhật thiết kế"]
    I --> J["SIT/UAT, đối soát và kiểm tra kiểm soát"]
    J --> K{"Bằng chứng đạt điều kiện đóng?"}
    K -- "Không" --> L["Defect/ngoại lệ, kế hoạch khắc phục và kiểm thử lại"]
    L --> I
    K -- "Có" --> M["Business/control sign-off và đóng gap"]
    G -- "Chấp nhận residual gap được phép" --> N["Ghi ngoại lệ, điều kiện, thời hạn và người theo dõi"]
    N --> O["Rà soát theo hạn/trigger; không xóa lịch sử"]
~~~

**Chú ý:** Nhánh **chấp nhận residual gap** không có nghĩa mọi residual gap đều được phép chuyển thành CLOSED. Trạng thái đóng theo ngoại lệ chỉ hợp lệ khi doanh nghiệp quy định rõ điều kiện và cấp duyệt, còn rủi ro tồn tại phải tiếp tục được giám sát bằng bản ghi riêng.

### Bộ trạng thái minh họa

| Trạng thái | Diễn giải và điều kiện chuyển |
|---|---|
| **DRAFT** | Đang ghi yêu cầu và phát hiện, chưa xác minh |
| **VALIDATION_REQUIRED** | Cần PoC, demo, dữ liệu hoặc kiểm tra thêm |
| **CONFIRMED_GAP** | Chủ nghiệp vụ xác nhận chênh lệch, có nguồn yêu cầu |
| **SOLUTION_REVIEW** | So sánh phương án và tác động |
| **PENDING_DECISION** | Đã trình người có quyền, chưa có kết luận |
| **DECISION_APPROVED** | Phương án được duyệt, chưa đồng nghĩa đã thực hiện |
| **IMPLEMENTING** | Đang cấu hình, phát triển, mua bổ sung hoặc sửa quy trình |
| **VERIFYING** | Đã triển khai, đang SIT/UAT/đối soát |
| **CLOSED_VERIFIED** | Đạt điều kiện đóng, có sign-off và bằng chứng |
| **ACCEPTED_RESIDUAL** | Chấp nhận tồn đọng trong giới hạn/thời hạn được phép, có hồ sơ rủi ro |
| **DEFERRED / REJECTED** | Hoãn hoặc bác có lý do và ảnh hưởng rõ |

Đây là trạng thái tham khảo. Dự án có thể dùng tên ngắn hơn, nhưng phải quản lý riêng **decision status**, **delivery status**, **test status** và **risk exception status** nếu gộp thành một danh mục dễ làm mất thông tin.

Không chuyển **PENDING_DECISION → CLOSED_VERIFIED** chỉ vì có biên bản họp nói “thống nhất phương án”.

## 8. Trường dữ liệu tối thiểu của sổ fit-gap

Sổ đăng ký giúp tìm, lọc và báo cáo; hồ sơ chi tiết chứa phân tích, bằng chứng và lịch sử. Một dòng cần đủ để truy đến bản gốc đáng tin.

| Nhóm | Trường đề xuất | Mục đích |
|---|---|---|
| Định danh | Gap ID, tiêu đề, chương trình/wave, ngày phát hiện | Tránh trùng và quản lý đợt triển khai |
| Nguồn | Requirement ID, process map, PoC/test/issue ID | Chứng minh gap phát sinh từ đâu |
| Phạm vi | Pháp nhân, phòng ban, phân hệ, giao diện, dữ liệu | Xác định tác động và người có quyền duyệt |
| Mô tả | Hành vi kỳ vọng, hành vi quan sát, điều kiện thử | Không lẫn nhu cầu với giải pháp |
| Độ nghiêm trọng | Mức tác động, yêu cầu bắt buộc, ngày cần quyết | Ưu tiên và chuyển cấp |
| Chủ sở hữu | Business owner, solution owner, risk owner | Không gộp trách nhiệm |
| Phương án | Danh sách lựa chọn, fit/config/add-on/custom/process | Cho phép giải thích cơ sở lựa chọn |
| Chi phí và lịch | One-off, recurring, phụ thuộc và ảnh hưởng đường găng | Đầu vào change control |
| Quyết định | Loại quyết định, người phê duyệt, ngày và điều kiện | Chứng minh thẩm quyền |
| Bằng chứng | Link PoC, test, tài liệu, log, sign-off | Xác minh độc lập |
| Triển khai | Work item/CR, thiết kế, bản cấu hình/mã | Theo dõi thực hiện |
| Nghiệm thu | Điều kiện đóng, SIT/UAT, đối soát, người xác nhận | Không đóng khi chưa kiểm chứng |
| Residual risk | Phạm vi, biện pháp bù, ngày hết hiệu lực, trigger | Kiểm soát tồn đọng |
| Lịch sử | Người sửa, lý do, version, hồ sơ thay thế | Lưu vết và kiểm toán |

### Quy ước định danh

Nên dùng mã ổn định, ví dụ **GAP-P2P-017**. Nếu một gap chứa hai vấn đề độc lập — chẳng hạn duyệt lại sau sửa chứng từ và phân quyền truy cập chéo pháp nhân — nên tách thành hai mã khi mức rủi ro, chủ thể phê duyệt hoặc tiêu chí đóng khác nhau.

Không dùng **số dòng trong Excel** làm định danh duy nhất nếu bảng có thể sắp xếp/lọc. Không đổi mã gap khi chuyển từ analysis sang delivery hoặc UAT; liên kết mã gap tới mã CR, mã test và quyết định.

## 9. Hồ sơ quyết định cần ghi những gì?

Đối với một gap có tác động lớn, quyết định nên được lưu thành một bản ghi riêng với mã **DEC**, không để toàn bộ lý do trong một ô “Comment”.

~~~text
DECISION ID:
GAP ID / REQUIREMENT ID:
CÂU HỎI PHẢI QUYẾT:
PHẠM VI / PHÁP NHÂN / WAVE / PHIÊN BẢN ERP:
TRẠNG THÁI GAP VÀ MỨC TÁC ĐỘNG:
NGƯỜI ĐỀ XUẤT / BUSINESS OWNER / CONTROL OWNER:
CẤP PHÊ DUYỆT VÀ CĂN CỨ THẨM QUYỀN:
CỔNG BẮT BUỘC / NGUỒN QUY ĐỊNH:
CÁC PHƯƠNG ÁN ĐƯỢC ĐÁNH GIÁ:
BẰNG CHỨNG / CHI PHÍ / GIỚI HẠN MỖI PHƯƠNG ÁN:
PHƯƠNG ÁN ĐƯỢC KHUYẾN NGHỊ VÀ LÝ DO:
CÁC Ý KIẾN KHÁC / RỦI RO / GIẢ ĐỊNH:
QUYẾT ĐỊNH CUỐI / PHẠM VI / NGÀY HIỆU LỰC:
ĐIỀU KIỆN, BIỆN PHÁP BÙ VÀ NGÀY RÀ SOÁT:
BẰNG CHỨNG PHÊ DUYỆT (LINK / VERSION / TIME):
HÀNH ĐỘNG / SOLUTION OWNER / DEADLINE:
CR / THIẾT KẾ / CẤU HÌNH / ADD-ON / CUSTOM CODE:
SIT / UAT / RECONCILIATION / CRITERIA FOR CLOSURE:
TRẠNG THÁI / LỊCH SỬ / DECISION THAY THẾ:
~~~

### “Approved” phải đủ nội dung để không bị diễn giải khác nhau

Một câu “Chấp thuận phát triển thêm” không nói được ai trả chi phí, khi nào hoàn thành, tiêu chí nghiệm thu là gì hay có chấp thuận rủi ro trong giai đoạn chờ không. Cần ghi cụ thể:

- **Phương án:** thành phần cấu hình/gói/mã hoặc thay quy trình nào.
- **Phạm vi:** pháp nhân, loại giao dịch, phân hệ, đợt triển khai.
- **Điều kiện:** ví dụ phải đạt test SoD, thử lại chức năng sau sửa, đối soát dữ liệu.
- **Giới hạn:** phần nằm ngoài quyết định hoặc chưa được chứng minh.
- **Người thực hiện:** owner và mốc giao hàng.
- **Bằng chứng phê duyệt:** danh tính, vai trò, thời điểm, bản quyết định đã duyệt.

Nếu có điều kiện mở như “phải kiểm tra thêm”, ghi tên người chịu trách nhiệm, cách kiểm, ngày cần hoàn tất và **hậu quả nếu chưa đạt**.

## 10. Bằng chứng chấp thuận gap: bốn lớp phải có

Một hồ sơ được xem là có căn cứ khi phân biệt đủ bốn lớp bằng chứng:

### Lớp 1 — Bằng chứng tồn tại của gap

Chứng minh chênh lệch so với yêu cầu gốc:

- Mã yêu cầu, tiêu chí chấp nhận và quy định có hiệu lực.
- Kịch bản thử, dữ liệu đầu vào, điều kiện cấu hình, phiên bản.
- Hành vi kỳ vọng và hành vi thực tế.
- Ảnh, kết quả test, log, biên bản workshop hoặc đối soát có người xác nhận.

### Lớp 2 — Bằng chứng phân tích lựa chọn

Giải thích vì sao chọn cách xử lý:

- Demo/PoC của các phương án khả thi và kết quả từng biến thể.
- Khả năng dùng chức năng chuẩn, cấu hình, gói bổ sung hoặc mã mở rộng.
- Ước tính công sức/chi phí, rủi ro bảo trì, nâng cấp, quyền và dữ liệu.
- Ý kiến nghiệp vụ, kiến trúc, vận hành, kiểm soát, tài chính liên quan.

### Lớp 3 — Bằng chứng phê duyệt

Chứng minh quyết định đã được đưa ra **đúng thẩm quyền**:

- Workflow ký duyệt, văn bản/chữ ký hợp lệ, biên bản có xác nhận hoặc record hệ thống đã được tổ chức quy định.
- Người phê duyệt, vai trò, ngày giờ, phiên bản hồ sơ, phạm vi chấp thuận.
- Điều kiện, ngoại lệ và ý kiến bất đồng đáng kể nếu có.
- Căn cứ vào ma trận ủy quyền, cấp chuyển duyệt và điều kiện bắt buộc.

### Lớp 4 — Bằng chứng thực thi và đóng

Chứng minh giải pháp đã được triển khai và hoạt động:

- Bản cấu hình hoặc package/release thật trên môi trường liên quan.
- Kết quả SIT/UAT, kiểm thử âm tính, đối soát số lượng/giá trị, regression.
- Biên bản xử lý defect, điều kiện còn mở và người chấp nhận.
- Chữ ký/xác nhận đóng của đúng chủ thể và bản ghi liên kết tới vận hành.

**Đừng thay thế lớp 4 bằng lớp 3.** Quyết định được duyệt có nghĩa là được phép triển khai phương án đã nêu; chưa có nghĩa gap đã được xử lý hoặc nghiệp vụ đã nghiệm thu.

## 11. Những bằng chứng không đủ để chốt gap

| Minh chứng chưa đủ | Vì sao chưa đủ | Cần bổ sung |
|---|---|---|
| “Vendor xác nhận có tính năng” | Chưa chứng minh trên phiên bản và biến thể thật | Demo/lab/PoC và log |
| “Đã họp, mọi người không phản đối” | Không rõ cấp duyệt và nội dung đã quyết | Record phê duyệt theo quy trình |
| “PM đã đóng ticket” | PM có thể chỉ quản lý tiến độ | Business/control sign-off theo tiêu chí |
| “Màn hình hiện Success” | Có thể sai dữ liệu/hạch toán hoặc quyền | Đối soát, audit, negative test |
| “Sẽ fix trong sprint sau” | Đó là cam kết kế hoạch, chưa là kết quả | Work item, owner, due date, retest |
| “Đã kiểm thử chức năng chuẩn” | Chưa nói rõ add-on hoặc customization phụ thuộc | Baseline package/config/release |
| “Đã được ký nghiệm thu UAT” | Chưa biết gap này nằm trong phạm vi kịch bản nào | Truy vết gap–test–evidence và ngoại lệ |
| “Chênh lệch chỉ nhỏ” | Có thể là dữ liệu tài chính hoặc kiểm soát bắt buộc | Mức trọng yếu có nguồn và quyết định đúng quyền |
| “Không có khiếu nại sau go-live” | Thiếu khiếu nại không chứng minh đã đạt tiêu chí | Kết quả đo/đối soát và theo dõi có giới hạn |

Khi bằng chứng đang thiếu, dùng trạng thái **PENDING_EVIDENCE** trong hệ thống nếu có, hoặc trạng thái tương đương đã quy định. Không tự hợp thức hóa bằng một đường link dẫn đến tài liệu lỗi thời, thiếu quyền truy cập hoặc không khớp version.

## 12. Quy trình tổ chức một buổi quyết định fit-gap

### Bước 1 — Chuẩn bị gói quyết định

Người điều phối chuẩn bị bản tóm tắt một gap: câu hỏi, mức ảnh hưởng, nguồn yêu cầu, bằng chứng chưa đáp ứng, phương án, chi phí/lịch, rủi ro còn lại và quyết định cụ thể cần cấp có thẩm quyền.

Đảm bảo người ra quyết định có thông tin trước buổi họp; các phản biện chuyên môn về dữ liệu, kiến trúc, kiểm soát được ghi rõ.

### Bước 2 — Xác minh phạm vi và điều kiện bắt buộc

Trước khi bàn giá hoặc lịch, hỏi: **“Phần nào bắt buộc? Ai có quyền thay đổi yêu cầu hoặc chấp nhận rủi ro này?”** Nếu điểm này chưa rõ, hoãn lựa chọn cuối và mở đầu việc xác nhận.

### Bước 3 — So sánh phương án

Trình bày cả phương án bị loại với lý do. Nếu PoC chưa đủ, ghi phần chưa thử và mốc thu bằng chứng. Với giải pháp kết hợp, chỉ ra từng thành phần có sẵn, cấu hình, add-on, mã riêng và phụ thuộc tích hợp.

### Bước 4 — Xác nhận tác động xuyên phòng ban

Ví dụ sửa luồng mua hàng có thể tác động tới ngân sách, kế toán phải trả, giới hạn phân quyền, báo cáo, dữ liệu đang mở, đào tạo và UAT; phải có ý kiến chủ các phạm vi liên quan khi quyết định ảnh hưởng trách nhiệm của họ.

### Bước 5 — Chốt lựa chọn và lập hồ sơ phê duyệt

Ghi phương án, giới hạn, điều kiện, người thực hiện, lịch hoàn thành, ngân sách nếu liên quan, bằng chứng phê duyệt và các quyết định/CR phụ thuộc. Nếu nhiều cấp phê duyệt, ghi rõ từng bước thay vì ghi “đã duyệt” ngay sau ý kiến một người.

### Bước 6 — Truyền đạt và đưa vào kế hoạch thực thi

Cập nhật sổ gap, backlog, blueprint, architecture decision, data mapping, cấu hình, kế hoạch test và change control. Giữ một nguồn ghi nhận chính và liên kết tới bản quyết định gốc.

### Bước 7 — Kiểm chứng, chấp nhận hoặc mở lại

Sau khi thực hiện, dùng kịch bản đã duyệt để kiểm tra. Khi kết quả không đạt, ghi defect và retest; khi thay đổi yêu cầu hoặc phương án, lập quyết định mới hoặc phiên bản có lịch sử đầy đủ. Chỉ đóng theo điều kiện đã quy định.

## 13. Ví dụ xuyên suốt: duyệt lại yêu cầu mua hàng sau thay đổi giá trị

*Tất cả số liệu và mã trong ví dụ là giả định học tập, không phải quy định hoặc báo giá của một ERP hay doanh nghiệp cụ thể.*

### 13.1. Gap được phát hiện

Tổ chức đang chọn và triển khai ERP mua hàng. Yêu cầu **REQ-P2P-021** đã được chủ quy trình và kiểm soát nội bộ xác nhận:

> Sau khi yêu cầu mua hàng (PR) đã được duyệt, nếu số tiền hoặc dữ liệu trọng yếu thay đổi, phê duyệt cũ phải hết hiệu lực và giao dịch phải được duyệt lại theo thẩm quyền áp dụng cho giá trị mới trước khi được phép phát đơn mua.

Để thử, nhóm dùng chính sách **giả định**:

- Đến và bao gồm 20 triệu VND: trưởng bộ phận duyệt.
- Trên 20 triệu đến và bao gồm 100 triệu VND: trưởng bộ phận rồi quản lý tài chính.
- Trên 100 triệu VND: thêm giám đốc được ủy quyền.
- Người tạo không được tự duyệt và không được vượt quyền theo pháp nhân.

Trong lab, PR-208 thuộc pháp nhân Alpha, trị giá 80 triệu VND, được duyệt hai cấp. Người có quyền sửa chuyển giá trị thành 125 triệu VND. Phiên bản ERP đang thử vẫn cho phép phát PO khi chưa có phê duyệt của giám đốc cho bản PR mới.

Hồ sơ gap:

| Trường | Giá trị minh họa |
|---|---|
| Gap ID | **GAP-P2P-017** |
| Nguồn | **REQ-P2P-021**, kết quả **TEST-P2P-044** |
| Phạm vi | Pháp nhân Alpha, workflow PR → PO |
| Kỳ vọng | Thay giá trị 80 → 125 triệu làm mất hiệu lực duyệt cũ và cần duyệt ba cấp |
| Quan sát | PO có thể phát mà thiếu phê duyệt cấp thứ ba |
| Trạng thái test | **FAIL** tại phiên bản ERP đã thử |
| Business owner | Chủ quy trình mua hàng |
| Control owner | Người sở hữu kiểm soát phê duyệt / SoD |
| Solution owner | Trưởng nhóm cấu hình ERP |
| Tác động | Nguy cơ cam kết mua không đúng thẩm quyền |
| Điều kiện chấp nhận | Không thể phát PO từ PR thay đổi chưa được duyệt lại; có audit |
| Trạng thái gap | **CONFIRMED_GAP**, chờ chọn cách xử lý |

Một lỗi kiểm soát được ghi rõ yêu cầu, hành vi, phạm vi và bằng chứng trước khi nhóm giải pháp đề xuất cách làm.

### 13.2. Các phương án xử lý và chi phí minh họa

Nhóm đưa ra bốn lựa chọn. Chi phí tính cho **ba năm**, đơn vị **triệu VND**, chỉ bao gồm phạm vi bổ sung trực tiếp của GAP-P2P-017; không đại diện TCO toàn hệ thống.

| Phương án | Mô tả | Phí triển khai một lần | Duy trì/năm | Tổng 3 năm | Rủi ro cần đánh giá |
|---|---|---:|---:|---:|---|
| **A — Cấu hình được hỗ trợ** | Dùng khả năng invalidation và duyệt lại trong rule engine chính thức | 72 | 12 | **108** | Giới hạn cấu hình và regression khi đổi rule |
| **B — Add-on** | Gói workflow chuyên biệt đã hỗ trợ các rule cần thiết | 35 | 28 | **119** | License, quyền gói, tương thích phiên bản |
| **C — Tùy chỉnh** | Extension handler vô hiệu hóa duyệt cũ khi có thay đổi | 95 | 24 | **167** | Chủ sở hữu mã, bảo trì và nâng cấp |
| **D — Kiểm tra thủ công** | Người mua tự phát hiện thay đổi và xin duyệt lại | 15 | 20 | **75** | Khó ngăn chặn tự động, thiếu bằng chứng đáng tin |

Cách tính: tổng ba năm = triển khai một lần + 3 × duy trì hằng năm. Do đó A = 72 + 3 × 12 = **108**; B = 35 + 3 × 28 = **119**; C = 95 + 3 × 24 = **167**; D = 15 + 3 × 20 = **75**.

Các con số giả định chưa gồm chi phí license ERP gốc, dữ liệu, hạ tầng, thuế, biến động nhân sự hay toàn bộ chi phí dự án. Trong thực tế, cần kiểm tra báo giá, phạm vi support và tránh cộng trùng bảo trì đã nằm trong phí gói.

### 13.3. Cổng bắt buộc và thử nghiệm

Chủ quy trình và control owner xác nhận ba cổng:

- **G1:** Thay dữ liệu trọng yếu sau duyệt làm mất hiệu lực tuyến duyệt cũ cho phiên bản chứng từ mới.
- **G2:** Không thể phát PO khi bản PR hiện tại chưa đạt đầy đủ phê duyệt; người tạo không tự duyệt.
- **G3:** Log thể hiện ai sửa, giá trị cũ/mới, phiên bản, người duyệt và thời điểm.

Các phương án **A, B, C** được dựng và thử với cùng dữ liệu; giả định A và B **PASS G1–G3**, C chỉ có thiết kế chưa thử trên phiên bản triển khai. Phương án D **FAIL G2** vì chỉ dựa vào người mua tự kiểm tra, không chặn giao dịch sai.

| Phương án | Kết quả lab giả định | Cách xử lý trong hồ sơ |
|---|---|---|
| A | PASS G1–G3 trên baseline đã ghi nhận | Đủ điều kiện đưa vào so sánh ưu tiên |
| B | PASS G1–G3 với add-on version xác định | Đủ điều kiện, ghi phụ thuộc gói |
| C | UNVERIFIED tại thời điểm quyết định | Không tính như đã đạt chỉ từ thiết kế |
| D | FAIL G2 | Không đủ điều kiện đáp ứng kiểm soát bắt buộc |

Không so sánh mọi phương án chỉ bằng tổng chi phí rồi chọn D vì rẻ nhất. Cũng không được xem một màn hình có nút “reapprove” là đã đạt G2 nếu hệ thống vẫn cho phát PO bằng đường khác hoặc tài khoản khác.

### 13.4. Đưa ra quyết định có điều kiện

Trong ví dụ, **A** có tổng chi phí trực tiếp thấp hơn B **11 triệu VND** trong ba năm và đạt các cổng ở điều kiện lab. Nhóm đề xuất A vì có bằng chứng phù hợp và ít phụ thuộc gói bổ sung hơn đối với phạm vi gap này. Tuy nhiên, lựa chọn **không chỉ căn cứ vào 11 triệu VND**: phải kiểm tra khả năng triển khai đồng nhất các pháp nhân, tính ổn định khi nâng cấp, an toàn và chi phí vận hành.

Hồ sơ quyết định minh họa:

~~~yaml
decisionId: "DEC-P2P-017"
gapId: "GAP-P2P-017"
requirementId: "REQ-P2P-021"
decisionType: "APPROVE_RESOLUTION_OPTION"
title: "Duyệt lại PR sau thay đổi dữ liệu trọng yếu"
scope:
  entities: ["Alpha"]
  process: "PR-to-PO"
  targetWave: "Wave 1"
recommendedOption: "A - cấu hình workflow được hỗ trợ"
alternatives:
  - "B - add-on"
  - "C - tùy chỉnh, chưa đủ bằng chứng"
  - "D - kiểm tra thủ công, không đạt kiểm soát"
businessOwner: "Chủ quy trình mua hàng"
controlOwner: "Chủ kiểm soát phê duyệt"
solutionOwner: "Trưởng nhóm cấu hình ERP"
decisionAuthority: "Cấp được ủy quyền theo ma trận dự án"
mandatoryCriteria: ["G1", "G2", "G3"]
labEvidence:
  - "RUN-P2P-044-A"
  - "RUN-P2P-045-A"
decisionStatus: "PENDING_APPROVAL"
proposedConditions:
  - "Chạy SIT tích hợp PR-PO, kiểm thử âm tính quyền"
  - "Chạy UAT với các mức 20, 100 và trên 100 triệu"
  - "Bảo đảm lịch sử duyệt còn truy xuất sau cutover"
closureEvidence:
  - "SIT-P2P-021"
  - "UAT-P2P-021"
  - "CTRL-P2P-021"
~~~

**Lưu ý:** Trường **PENDING_APPROVAL** được dùng có chủ ý. Đây là mẫu *đề xuất* chưa có chữ ký, ngày phê duyệt và chứng cứ chấp thuận chính thức. Sau khi cấp có quyền ký duyệt, mới ghi quyết định có hiệu lực và dẫn tới bằng chứng thật.

### 13.5. Sau quyết định vẫn chưa được đóng gap

Giả sử A được phê duyệt hợp lệ. Solution owner cần:

1. Lưu bản cấu hình rule đã duyệt, phiên bản và quy trình cấp quyền thay đổi.
2. Cập nhật blueprint PR–PO và ma trận phê duyệt theo pháp nhân.
3. Cấu hình, kiểm tra ngưỡng biên, quyền và sửa sau duyệt trên môi trường triển khai.
4. Tạo SIT cho hành vi qua các hệ thống và UAT cho nghiệp vụ.
5. Xử lý các defect phát hiện; chạy lại đầy đủ test liên quan nếu thay đổi rule.
6. Đánh giá các PR/PO đang mở khi cutover và cách giữ lịch sử phê duyệt cũ.
7. Thu business sign-off và control sign-off theo ma trận nghiệm thu.

Chỉ khi có đầy đủ bằng chứng đạt điều kiện đóng, hồ sơ GAP-P2P-017 mới có thể chuyển thành **CLOSED_VERIFIED**. Nếu ở UAT nhóm phát hiện tài khoản có đồng thời hai vai trò tự phê duyệt được, gap phải giữ mở dù các ca kiểm thử đơn giản đều PASS.

### 13.6. Tình huống điều kiện kiểm chứng thất bại

Giả sử trong SIT, một API tích hợp tạo PO trực tiếp từ PR 125 triệu, bỏ qua điểm kiểm tra mới cấu hình. Điều này làm lộ gap **xuyên hệ thống** mà lab trong một màn hình chưa bao phủ.

Cần:

- Ghi defect với đường tái hiện qua API, transaction ID và dữ liệu trước/sau.
- Đánh giá tác động tới thiết kế tích hợp, tài khoản dịch vụ và quyền phát hành PO.
- Xác định liệu còn giữ phương án A, cần mở rộng cấu hình hay bổ sung cơ chế khác; nếu thay đổi đáng kể, tạo quyết định mới và xử lý change control.
- Thử lại ở cả giao diện và API, cùng kịch bản âm tính theo vai trò.
- Giữ GAP-P2P-017 ở trạng thái **VERIFYING hoặc IMPLEMENTING**, không “đóng tạm cho đủ tiến độ”.

Vấn đề này cho thấy **bằng chứng chấp thuận phương án không thể thay thế bằng chứng kiểm chứng end-to-end**.

## 14. Chấp nhận residual gap: chỉ khi rủi ro được phép và đã được duyệt

Có những gap không thể xử lý ngay hoặc chỉ có thể xử lý một phần trước wave đầu. Khi đó tổ chức có thể xem xét **chấp nhận phần còn lại trong giới hạn**, nhưng quy trình phải đặc biệt rõ ràng.

Hồ sơ residual gap tối thiểu cần:

| Trường | Nội dung cần ghi |
|---|---|
| Phần còn lại | Yêu cầu nào không được đáp ứng đầy đủ, trong luồng nào |
| Rủi ro và tác động | Kịch bản xảy ra, mức tổn thất/gián đoạn, các bên bị ảnh hưởng |
| Kiểm soát bắt buộc | Ràng buộc nào không thể miễn trừ; nguồn chính sách |
| Kiểm soát bù trừ | Ai kiểm tra thủ công, bằng chứng nào, tần suất và cách chuyển cấp |
| Phạm vi | Pháp nhân, vai trò, sản phẩm, giới hạn giá trị hoặc số giao dịch |
| Thời hạn | Ngày hết hiệu lực và mốc phải đánh giá lại |
| Chủ rủi ro | Cá nhân/vai trò chịu trách nhiệm theo dõi và xác nhận |
| Thẩm quyền chấp nhận | Người/cấp có quyền chấp nhận rủi ro loại này |
| Phương án khắc phục | Chủ thực hiện, kế hoạch, ngân sách, tiêu chí đóng |
| Trigger mở lại | Mất kiểm soát, sự cố, đổi quy định, vượt khối lượng hoặc đến hạn |
| Bằng chứng | Phê duyệt, kiểm tra bù, báo cáo và lịch sử rà soát |

**Không thể “accept gap” để bỏ qua yêu cầu pháp lý, tiêu chí tài chính hoặc kiểm soát bắt buộc khi người ký không có quyền miễn trừ.** Nếu ràng buộc cấm ngoại lệ, cần xử lý gap hoặc điều chỉnh phạm vi/điểm go-live phù hợp thẩm quyền.

### Phân biệt chấp nhận có điều kiện và đóng hẳn

- **Approved resolution conditionally:** Chấp thuận một cách xử lý nhưng phải hoàn tất thử nghiệm, kiểm soát hoặc phê duyệt khác trước khi vận hành.
- **Accepted residual risk:** Đồng ý giữ lại một mức chênh lệch trong phạm vi cho phép, có thời hạn và người theo dõi.
- **Verified closure:** Đã thực hiện, kiểm chứng và có người có thẩm quyền xác nhận đạt tiêu chí đóng.

Ba kết luận này phải xuất hiện dưới **loại quyết định/trạng thái khác nhau**. Nếu dùng cùng từ “Approved”, người đọc không biết liệu đã được phép chạy thật hay chưa.

## 15. Gap dữ liệu: bằng chứng chấp thuận phải có đối soát

Ví dụ thứ hai là một gap ở kế hoạch di chuyển công nợ phải trả:

> Hệ thống nguồn có các hóa đơn ngoại tệ còn mở. ERP mới đã nhận đủ số dòng, nhưng khi đối soát theo pháp nhân, loại tiền và đối tượng, tổng giá trị quy đổi không khớp tại cùng ngày chốt.

Đây không thể được xử lý bằng một email “chấp thuận sai lệch nhỏ” nếu không biết nguyên nhân và chính sách chênh lệch.

Trước quyết định, phải ghi:

1. **Ngày và giờ chốt:** cùng kỳ dữ liệu, múi giờ, tỷ giá và phiên bản nguồn.
2. **Phạm vi:** pháp nhân, đối tượng công nợ, loại tiền, số chứng từ, số dư nguyên tệ và giá trị quy đổi.
3. **Công thức và chính sách:** nguồn tỷ giá, cách làm tròn, phương pháp hạch toán và tài khoản liên quan.
4. **Bằng chứng:** extract nguồn, file mapping, log migration, báo cáo nhập đích, đối soát chi tiết và tổng hợp.
5. **Phân tích nguyên nhân:** thiếu dòng, trùng, sai mapping, tỷ giá, ngày chốt, giao dịch mở/đã tất toán.
6. **Phương án:** sửa nguồn, sửa mapping, chuyển lại, điều chỉnh hợp lệ hoặc hoãn nhóm dữ liệu.
7. **Thẩm quyền:** chủ dữ liệu, kế toán và cấp quyết định cutover nếu có ảnh hưởng thời điểm chuyển.
8. **Tiêu chí đóng:** ngưỡng do chính sách cho phép, cách kiểm chứng lại và bản đối soát có xác nhận.

### Số liệu minh họa

Giả sử số dư **nguyên tệ** theo báo cáo nguồn đã chốt gồm:

| Pháp nhân | Loại tiền | Số dư nguyên tệ nguồn | Số dư nguyên tệ ERP mới | Chênh |
|---|---|---:|---:|---:|
| Alpha | USD | 25.000 | 24.500 | -500 |
| Beta | USD | 12.000 | 12.000 | 0 |
| Alpha | VND | 600.000.000 | 600.000.000 | 0 |

Mức thiếu **500 USD** tại Alpha không thể bị che khuất bằng cách cộng 25.000 USD và 600 triệu VND thành một số tổng không có nghĩa. Cần tìm chứng từ, trạng thái và ngày chốt tạo sai khác, đồng thời đối chiếu giá trị sổ cái theo chính sách. Những số liệu trên là giả định học tập, không phải ngưỡng sai lệch được chấp nhận.

Nếu kiểm soát áp dụng yêu cầu **khớp hoàn toàn theo chứng từ và nguyên tệ**, không có quyền xem 500 USD là “nhỏ và chấp nhận được”. Quyết định hợp lệ có thể là sửa mapping, chạy lại migration hoặc hoãn hạng mục cutover; phải giữ gap mở cho đến khi có bằng chứng đóng đúng tiêu chí.

## 16. Truy vết từ gap đến giải pháp, kiểm thử và vận hành

Sổ gap không nên là một bảng rời rạc. Mã gap cần tạo chuỗi dữ liệu để người khác truy ngược khi thay yêu cầu, phát sinh defect hoặc đánh giá vận hành.

~~~text
REQ-P2P-021: Duyệt lại PR sau thay đổi dữ liệu
       |
       v
GAP-P2P-017: Phiên bản thử không vô hiệu hóa duyệt cũ
       |
       +--> EVD-LAB-044: Kịch bản và kết quả FAIL ban đầu
       +--> OPT-A/B/C/D: So sánh và rủi ro phương án
       |
       v
DEC-P2P-017: Phương án duyệt và điều kiện
       |
       +--> CR-P2P-017: Thay đổi phạm vi/chi phí nếu cần
       +--> CFG-P2P-017: Cấu hình workflow và phiên bản
       +--> SEC-P2P-017: Ma trận quyền/SoD
       |
       v
SIT-P2P-021: API, thay giá trị, hồi quy, audit
       |
       v
UAT-P2P-021: Biến thể nghiệp vụ và sign-off
       |
       v
CUT-P2P-021: Quy tắc với chứng từ mở và lịch sử duyệt
       |
       v
OPS-P2P-021: Hướng dẫn hỗ trợ và kiểm soát thay đổi
       |
       v
GAP-P2P-017: CLOSED_VERIFIED (nếu đúng điều kiện)
~~~

Các mã chỉ minh họa. Chuỗi truy vết thực tế phải dùng đường dẫn bền vững và bản phiên có thể truy xuất.

### Truy xuôi và truy ngược

- **Truy xuôi:** Nếu REQ-P2P-021 thay đổi ngưỡng hoặc bổ sung một pháp nhân, gap, quyết định, cấu hình, test và tài liệu nào phải rà soát?
- **Truy ngược:** Vì sao workflow có rule “reset approval after amount change”? Ai đã duyệt, bằng chứng nào cho thấy giải pháp được yêu cầu?
- **Truy nghiệm thu:** Những bằng chứng SIT/UAT nào thực sự bao phủ GAP-P2P-017, bản build nào được kiểm chứng và còn defect nào?
- **Truy vận hành:** Nếu người dùng gặp trường hợp phê duyệt sai, đội hỗ trợ tìm owner, tài liệu rule và lịch sử quyết định ở đâu?

**Có link không đồng nghĩa truy vết đã đầy đủ.** Cần đúng phiên bản, đúng loại đối tượng và còn truy cập được. Đặc biệt với dữ liệu nhạy cảm, quyền đọc bằng chứng phải theo chính sách, không đưa log chứa dữ liệu cá nhân vào thư mục công khai để “dễ kiểm toán”.

## 17. Quản lý thay đổi quyết định và giữ dấu vết lịch sử

Một phương án đã duyệt có thể bị thay thế khi PoC/UAT thất bại, sản phẩm đổi phiên bản, chi phí tăng hoặc yêu cầu nghiệp vụ mới phát sinh. Cần:

1. Giữ bản quyết định đã duyệt và lý do lúc đó.
2. Ghi **sự kiện kích hoạt** xem xét lại: defect, thay đổi yêu cầu, rủi ro mới, thay đổi ngân sách hoặc hạn giao.
3. Lập đề xuất phương án mới hoặc revision có lịch sử rõ ràng, nêu nội dung thay đổi.
4. Đánh giá lại ảnh hưởng đến thiết kế, dữ liệu, phân quyền, tích hợp, kiểm thử, tài liệu vận hành và cutover.
5. Phê duyệt lại ở cấp tương ứng nếu thay đổi vượt quyền hoặc thay đường cơ sở.
6. Cập nhật quan hệ **supersedes/supersededBy**, hiệu lực và người đang sử dụng bản cũ.
7. Chạy lại kiểm thử liên quan và cập nhật tiêu chí đóng.

**Không sửa ngược lý do ban đầu** để khiến quyết định cũ trông như luôn biết điều sẽ xảy ra. Nhật ký quyết định cần thể hiện thông tin tại thời điểm mỗi lần duyệt.

### Ví dụ thay thế có thể kiểm tra

Quyết định ban đầu chọn cấu hình A. Khi test tích hợp phát hiện API bypass rule, nhóm đánh giá thêm phương án extension B. Nếu B được duyệt thay A:

- Quyết định cũ ghi **SUPERSEDED**, có liên kết đến quyết định mới.
- Quyết định mới có lý do, tác động, version, chi phí và người duyệt.
- Backlog cấu hình và mã cập nhật theo thiết kế mới.
- Kịch bản test và điều kiện đóng vẫn được truy đến REQ-P2P-021.
- Chủ rủi ro xác nhận có phát sinh residual gap mới không.

Một lỗi không nhất thiết buộc thay đổi phương án; nhưng **quyết định có đổi hay không** cần dựa trên bằng chứng và thẩm quyền, không dựa vào suy đoán của người điều phối.

## 18. Mô hình tổ chức hồ sơ và quyền truy cập

Dự án có thể sử dụng công cụ theo dõi công việc, bảng tính có kiểm soát hoặc hệ thống ALM/ERP delivery. Công cụ nào cũng cần giải quyết các yêu cầu:

- **Nguồn bản ghi chính thức:** một bản gap có mã ổn định và trạng thái hiện tại.
- **Phân quyền:** người nhập, sửa, duyệt, thay trạng thái, xem bằng chứng được xác định.
- **Lịch sử sửa đổi:** ai, khi nào, từ gì sang gì, lý do thay đổi.
- **Liên kết tạo phẩm:** yêu cầu, decision, CR, config, code, test, evidence và vận hành.
- **Ngày hiệu lực:** phân biệt trạng thái được duyệt cho wave/pháp nhân/ERP build nào.
- **Kiểm soát bằng chứng:** quản lý thông tin nhạy cảm, truy cập và thời hạn lưu theo quy định.
- **Báo cáo:** gap đang chờ quyết định, quá hạn, còn thiếu chứng cứ, residual risk sắp hết hạn.
- **Bàn giao:** đội vận hành thấy các ngoại lệ có điều kiện và người phải rà soát.

Nếu dùng bảng tính, cân nhắc không đặt tất cả ảnh/log trong một ô. Hãy lưu **URL/ID tham chiếu** đến hệ thống được kiểm soát và chỉ giữ thông tin cần tìm trong bảng đăng ký. Không nên gửi nhiều bản sao file qua email mà thiếu nguồn chính thức.

### Quy tắc chất lượng dữ liệu hồ sơ

- Mỗi gap có **một business owner hiện hành** và cơ chế thay owner khi nhân sự đổi.
- Mỗi quyết định có **người có thẩm quyền**, không dùng tên nhóm chung nếu không có quy tắc biểu quyết/đồng ký.
- Mỗi bằng chứng chỉ đến **đối tượng và phiên bản** đã được kiểm tra.
- Mọi ngoại lệ có **ngày xem xét lại** hoặc trigger được định nghĩa.
- Mọi gap CLOSED có **lý do đóng và bằng chứng**, không chỉ có ngày cập nhật.
- Các thay đổi scope/cost có tham chiếu CR tương ứng khi đường cơ sở bị ảnh hưởng.

## 19. Báo cáo quản trị gap và chỉ số theo dõi

Một danh sách có nhiều dòng CLOSED chưa chứng minh chương trình ERP đã sẵn sàng. Chỉ số nên cho thấy **chất lượng quyết định và rủi ro tồn đọng**, không chỉ số lượng ticket.

| Chỉ số | Cách hiểu và nguồn |
|---|---|
| Gap đang chờ quyết định | Các gap đã đủ phân tích nhưng chưa có quyết định hợp lệ |
| Gap quá hạn theo mức tác động | Các mục chưa hoàn tất tại thời hạn đã chốt, phân loại high/medium/low |
| Tỷ lệ gap có đủ owner | Gap có business/solution/risk owner phù hợp / tổng gap trong phạm vi |
| Tỷ lệ quyết định có bằng chứng phê duyệt | Quyết định có record người duyệt, ngày, nội dung, version / quyết định cần phê duyệt |
| Tỷ lệ gap CLOSED có bằng chứng kiểm chứng | Gap đã đóng có SIT/UAT/đối soát theo tiêu chí / tổng gap CLOSED thuộc diện phải thử |
| Residual gap sắp hết hạn | Số ngoại lệ đã được chấp nhận sắp tới hạn rà soát |
| Gap phải mở lại | Số gap đóng rồi phát hiện thiếu điều kiện, đổi yêu cầu hoặc test thất bại |
| Tác động đường găng | Gap đang chặn thiết kế, build, SIT/UAT, migration hay quyết định go-live |

Khi báo tỷ lệ, nêu rõ **kỳ đo, tập gap, định nghĩa trạng thái và tiêu chí “đủ”**. Một gap liên quan rủi ro sổ cái nghiêm trọng có thể quan trọng hơn hàng chục gap nhỏ về tiện ích, vì vậy phải có đánh giá tác động cùng số lượng.

### Phân tích tồn đọng theo tuổi và trách nhiệm

Để xử lý đúng nút thắt, phân nhóm:

1. Chờ nghiệp vụ chốt yêu cầu.
2. Chờ PoC/bằng chứng kỹ thuật.
3. Chờ cấp có thẩm quyền quyết định.
4. Đã duyệt nhưng chưa có nguồn lực triển khai.
5. Đã triển khai nhưng chưa qua SIT/UAT hoặc đối soát.
6. Đã chấp nhận residual gap, đang trong hạn rà soát.

Mỗi nhóm cần người chịu trách nhiệm và hành động khác nhau; thúc ép solution owner viết code không giải quyết được một gap đang thiếu quyết định về chính sách kế toán.

## 20. Các sai sót thường gặp và cách sửa

| Sai sót | Hệ quả | Khắc phục |
|---|---|---|
| Gộp “owner” và “approver” vào một tên | Phê duyệt thiếu thẩm quyền hoặc thiếu người chịu trách nhiệm | Tách business, solution, risk owner và decision authority |
| Chỉ ghi “gap: cần tùy chỉnh” | Bỏ qua nguyên nhân và phương án khác | Liên kết yêu cầu, test và so sánh S/C/A/X/process change |
| Coi workshop thống nhất là quyết định cuối | Không có bằng chứng người có quyền ký | Lưu record phê duyệt đúng kênh |
| Chọn phương án chi phí thấp dù FAIL kiểm soát | Hệ thống chạy được nhưng vi phạm yêu cầu | Áp cổng bắt buộc trước khi xếp hạng |
| Xem “approved solution” là “closed gap” | Thiếu SIT/UAT, đối soát hoặc xác nhận | Tách trạng thái quyết định, delivery, verification |
| Chấp nhận residual gap không thời hạn | Rủi ro bị bỏ quên sau go-live | Scope, control owner, expiry, trigger, biện pháp bù |
| Chấm UAT PASS bằng screenshot | Không phát hiện sai giá trị, quyền hoặc tích hợp | Kết quả đo, audit, negative test, đối soát |
| Xóa lý do quyết định cũ khi thay phương án | Không kiểm toán được đánh đổi | Giữ revision và supersession link |
| Ghi “nhà cung cấp sẽ làm” không chủ delivery | Không có cam kết nguồn lực/hạn | Assign owner, work item, điều kiện bàn giao |
| Coi mọi chênh lệch số dư có thể accept | Sai lệch kế toán/đối soát nghiêm trọng | Chốt kỳ, phân tích chứng từ và quy tắc chấp nhận |
| Không cập nhật test sau thay rule | UAT vẫn thử yêu cầu cũ | Impact analysis và liên kết requirement–test |
| Không ghi điều kiện cho wave/pháp nhân | Một quyết định bị áp dụng sai phạm vi | Lưu scope, target version, effective date |

## 21. Checklist trước khi xác nhận và đóng gap

### Trước khi trình duyệt phương án

- [ ] Gap có **mã, yêu cầu gốc, phạm vi và mô tả kỳ vọng/thực tế**.
- [ ] Đã phân biệt *gap đã xác nhận* với *chưa kiểm chứng* hoặc *defect*.
- [ ] Chủ nghiệp vụ, solution owner và chủ rủi ro/kiểm soát phù hợp được xác định.
- [ ] Đã xem chức năng chuẩn, cấu hình, add-on, tùy chỉnh và thay đổi quy trình khi thích hợp.
- [ ] Các cổng bắt buộc và nguồn chính sách đã được chủ có quyền xác nhận.
- [ ] Bằng chứng so sánh gắn đúng version, dữ liệu và test.
- [ ] Chi phí, thời gian, phụ thuộc và tác động tới các phòng ban được trình bày.
- [ ] Người quyết định có thẩm quyền đối với nội dung và mức thay đổi.
- [ ] Quyết định dự kiến có điều kiện, hạn, owner và tiêu chí kiểm chứng.

### Trước khi ghi CLOSED_VERIFIED

- [ ] Phương án đã triển khai đúng bản được phê duyệt, có version/đường link rõ ràng.
- [ ] Test case/đối soát bao phủ đúng yêu cầu, cả nhánh âm tính và ngoại lệ trọng yếu.
- [ ] Defect liên quan đã xử lý hoặc có quyết định chấp nhận riêng theo quyền.
- [ ] Các thay đổi dữ liệu, phân quyền, tích hợp và quy trình đã được đánh giá lại.
- [ ] Có **business sign-off** và **control sign-off** nếu điều kiện bắt buộc liên quan.
- [ ] Điều kiện residual gap và kế hoạch theo dõi đã được ghi nếu vẫn còn phần chưa đáp ứng.
- [ ] Các tài liệu fit-gap, blueprint, UAT, cutover và runbook được liên kết đúng phiên bản.
- [ ] Hồ sơ giữ được ngày, người, cơ sở chấp thuận và lịch sử thay đổi.

## 22. Bài tập vận dụng

### Đề bài: xét duyệt gap về đồng bộ trạng thái nhận hàng

Một doanh nghiệp triển khai ERP kết nối hệ thống quản lý kho. Yêu cầu **REQ-INT-031** quy định khi WMS đã xác nhận nhận hàng, ERP phải ghi nhận đúng **một** phiếu nhận vào kho hoặc hàng chờ kiểm theo quy tắc, bảo toàn mã lô và đối soát được số lượng. Trong PoC, WMS gửi lại cùng sự kiện hai lần sau gián đoạn mạng; ERP tạo hai chứng từ nhận. Nhóm tích hợp báo rằng có thể sửa qua một dịch vụ chống trùng, nhưng hiện chưa thử trong môi trường tích hợp đầy đủ. Việc thay đổi dự kiến tăng chi phí và chậm mốc SIT.

Nhóm dự án có ba lựa chọn giả định:

- **A — Cấu hình chuẩn:** cần xác nhận xem ERP có cơ chế idempotency hỗ trợ đối với loại giao dịch này.
- **B — Dịch vụ tùy chỉnh chống trùng:** có thiết kế sơ bộ, chưa có bằng chứng từ SIT.
- **C — Đối soát thủ công cuối ngày:** có thể phát hiện số trùng sau khi ghi, nhưng chưa chắc ngăn chứng từ/giá trị sai được đưa vào quy trình tiếp theo.

**Yêu cầu:**

1. Viết mô tả gap gồm kỳ vọng, quan sát, nguồn yêu cầu, ảnh hưởng kho/kế toán và trạng thái hiện tại.
2. Xác định business owner, solution owner, data/integration owner, control owner và người/cấp cần duyệt.
3. Đặt ba điều kiện bắt buộc cho kịch bản này, có cách đo và nguồn bằng chứng.
4. Phân tích vì sao A/B/C **chưa thể được đánh dấu CLOSED_VERIFIED** theo dữ kiện đề bài.
5. Lập bản tóm tắt quyết định và một bảng bằng chứng cần thu trước khi chọn phương án.
6. Đề xuất ít nhất ba kịch bản SIT/UAT, có thử gửi lặp, lỗi mạng và đối soát lô.
7. Nêu khi nào cần CR và cách chuyển gap thành điều kiện chặn hoặc cho phép cutover.

### Hướng dẫn tự đối chiếu

Một đáp án đầy đủ nên bao gồm:

- **GAP-INT-031 (mã ví dụ):** điều kiện chống trùng chưa đạt trong PoC, có log chứng từ nhận từ một event ID.
- **Cổng G1:** một mã sự kiện nghiệp vụ hợp lệ chỉ tạo một lần nhận có hiệu lực trong ERP.
- **Cổng G2:** không mất sự kiện hợp lệ sau mất mạng, có cơ chế retry/đối soát với số nguồn–đích.
- **Cổng G3:** mã lô, số lượng, kho và trạng thái chất lượng nhất quán; không cho hàng chưa đạt đi vào tồn khả dụng.
- **A:** thiếu bằng chứng cấu hình thực tế và giới hạn cơ chế chuẩn.
- **B:** cần code/release, chủ bảo trì, thử trên môi trường tích hợp và regression.
- **C:** có thể là kiểm soát phát hiện bổ sung nhưng **không tự chứng minh đáp ứng yêu cầu chống trùng**.
- **Phê duyệt:** chủ kho/chủ quy trình nhận hàng, kế toán tồn kho, integration lead, chủ kiểm soát và cấp có quyền duyệt thay đổi ngân sách/tiến độ nếu vượt baseline.
- **Chuỗi truy vết:** REQ-INT-031 → GAP-INT-031 → lab/POC → DEC → CR/config/custom → SIT/UAT → đối soát → người có quyền sign-off.
- **Kết luận:** giữ gap mở tới khi phương án được chấp thuận, triển khai và có bằng chứng đủ; không tự dùng “sẽ sửa” làm lý do đóng.

## 23. Ghi nhớ

Ghi quyết định fit-gap là việc tạo **một chuỗi trách nhiệm và bằng chứng xuyên suốt**: yêu cầu nào chưa đạt, phương án nào được cân nhắc, ai có quyền chọn, rủi ro nào được chấp nhận, công việc nào được giao, và bằng chứng nào xác nhận kết quả sau triển khai.

Điểm quan trọng nhất là phân biệt **phê duyệt phương án xử lý**, **chấp nhận phần gap còn lại** và **đóng gap sau kiểm chứng**. Một hồ sơ có owner đúng, thẩm quyền rõ, điều kiện kiểm soát và lịch sử không bị mất giúp dự án ERP quản lý tốt fit-gap, thay đổi phạm vi, tích hợp, phân quyền, di chuyển/đối soát dữ liệu, SIT/UAT, chuyển đổi hệ thống, nghiệm thu và bàn giao vận hành.
