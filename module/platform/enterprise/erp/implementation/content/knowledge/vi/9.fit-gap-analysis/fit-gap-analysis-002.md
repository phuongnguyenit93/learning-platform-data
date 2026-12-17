# Phân loại khoảng cách thành quy trình, cấu hình, dữ liệu hoặc phần mềm

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **fit** (phù hợp), **gap** (khoảng cách) và **chưa đủ bằng chứng** khi so yêu cầu nghiệp vụ với năng lực ERP.
2. Xác định **nguyên nhân chính** của gap thuộc bốn nhóm: **quy trình, cấu hình, dữ liệu hoặc phần mềm**, và nêu các tác động phụ nếu vấn đề liên quan nhiều nhóm.
3. Phân biệt gap với **lỗi triển khai (defect)**, **yêu cầu chưa chốt**, dữ liệu kiểm thử sai hoặc khác biệt về cách thao tác.
4. Lập sổ fit-gap có mã truy vết, bằng chứng, trách nhiệm, phương án xử lý, tác động và tiêu chí đóng.
5. Đề xuất cách xử lý giữ ưu tiên tính năng chuẩn ERP nhưng vẫn bảo vệ kiểm soát nghiệp vụ, chất lượng dữ liệu và nghiệm thu xuyên phòng ban.

Trong module **ERP_IMPLEMENTATION**, triển khai ERP là quá trình lập kế hoạch và thực hiện từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; đồng thời tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Fit-gap nối **khảo sát hiện trạng (as-is)** với **thiết kế cách làm đích (to-be)**: phân loại đúng giúp tránh tùy biến khi chỉ cần chuẩn hóa dữ liệu, hoặc ngược lại cố ép nghiệp vụ vào một sản phẩm thực sự thiếu kiểm soát bắt buộc.

## 1. Fit-gap đang so sánh điều gì?

**Fit-gap analysis** đối chiếu **yêu cầu to-be đã được chủ nghiệp vụ xác nhận** với **năng lực thực tế của giải pháp ERP trong phạm vi, phiên bản và cấu hình đang đánh giá**. Kết luận thường có ba trạng thái:

- **Fit:** giải pháp đáp ứng được yêu cầu trong phạm vi dự án, bao gồm khi sử dụng tính năng chuẩn và thiết lập được hỗ trợ.
- **Gap:** tồn tại khác biệt cần ra quyết định hoặc thực hiện công việc bổ sung để đáp ứng yêu cầu hợp lệ.
- **Unverified / Needs clarification:** chưa rõ yêu cầu hoặc thiếu môi trường, dữ liệu, quyền, bằng chứng để xác nhận fit hay gap.

Ba khái niệm cần tách: **cách đang làm (as-is)**, **cách cần làm (to-be)** và **cách giải pháp có thể đáp ứng**. Không phải mọi bước as-is đều cần giữ. Ví dụ, việc gửi Excel từ mua hàng sang kho có thể là điểm nghẽn cần xóa bỏ khi ERP đã xử lý giao dịch thống nhất, không phải một chức năng Excel mới cần lập trình.

**Đừng gọi “fit” chỉ vì có màn hình phù hợp tên gọi.** Màn hình đơn mua có thể tạo chứng từ nhưng không kiểm soát được duyệt theo hạn mức, nhận một phần, hóa đơn vượt số nhận, quyền người dùng hay xử lý tích hợp lỗi. Một yêu cầu chỉ thực sự được chứng minh khi có **đầu vào, vai trò, kết quả, ngoại lệ và tiêu chí nghiệm thu**.

Ngược lại, chưa thấy nút thao tác không chứng minh sản phẩm thiếu năng lực. Trước khi kết luận phải kiểm tra **phiên bản ứng dụng, chức năng đã kích hoạt, quyền, dữ liệu và cơ chế cấu hình được hỗ trợ**, rồi ghi bằng chứng thử nghiệm.

## 2. Bốn loại khoảng cách cốt lõi

| Loại gap | Câu hỏi chẩn đoán | Dấu hiệu thường gặp | Hướng xử lý chính |
|---|---|---|---|
| **Quy trình (Process)** | Chính sách, trình tự hoặc cách phối hợp nghiệp vụ đã rõ và phù hợp mục tiêu chưa? | Các bộ phận làm khác nhau; chưa thống nhất quyền duyệt; quy tắc as-is mâu thuẫn; điểm bàn giao chưa rõ. | Process owner xác nhận to-be, chuẩn hóa chính sách, vai trò, ngoại lệ và cách đào tạo. |
| **Cấu hình (Configuration)** | ERP đã hỗ trợ quy tắc nhưng tham số, workflow, role hoặc tài khoản chưa được thiết lập đúng? | Thiếu ngưỡng duyệt; chưa bật quản lý lô; chính sách hóa đơn hoặc quyền chưa đúng. | Cấu hình trong phạm vi hỗ trợ, kiểm thử lại cả luồng chuẩn và ngoại lệ. |
| **Dữ liệu (Data)** | Đầu vào có đúng nghĩa, đủ, sạch, nhất quán, mapping và đối soát được không? | Mã trùng; thiếu trường; đơn vị tính sai; công nợ lệch; mất tham chiếu giữa chứng từ. | Data owner xác nhận nguồn chuẩn, làm sạch, mapping, migration thử và đối soát. |
| **Phần mềm (Software)** | Sau khi xác minh quy trình, dữ liệu, cấu hình được hỗ trợ, giải pháp vẫn thiếu năng lực kỹ thuật bắt buộc? | Thiếu API, chức năng, quy tắc xử lý, báo cáo hoặc cơ chế chống xử lý lặp cần có. | Xem chức năng/module bổ sung, tích hợp, mở rộng, phát triển hoặc đổi phương án có duyệt. |

**Phân loại theo nguyên nhân được chứng minh, không theo chỗ xuất hiện lỗi.** Một báo cáo công nợ sai có thể bắt nguồn từ dữ liệu nguồn, mapping, thiết lập tài khoản, hành vi phần mềm hoặc chính sách ghi nhận chưa thống nhất. Màn hình kế toán có lỗi không đồng nghĩa “software gap về kế toán”.

### 2.1. Process gap — khoảng cách quy trình

Phát sinh khi cách vận hành và trách nhiệm chưa phù hợp hoặc chưa được thống nhất:

- Chi nhánh A yêu cầu trưởng mua duyệt mọi đơn; chi nhánh B chỉ duyệt đơn vượt hạn mức; chưa có một quy tắc áp dụng toàn hệ thống.
- Kho nói giao hàng xong khi xuất khỏi vị trí, kế toán cho rằng phải có xác nhận bàn giao cho đơn vị vận tải; chưa thống nhất mốc và chứng cứ.
- Người dùng muốn giữ cách tự tạo và tự phê duyệt nhà cung cấp dù chính sách kiểm soát yêu cầu tách người đề nghị, xác minh và phê duyệt.
- Hai bộ phận dùng bảng tính riêng để ghi nhận cùng một giao dịch và chưa xác định dữ liệu nào là nguồn tin cậy.

**Bằng chứng:** as-is và to-be, chính sách/ma trận thẩm quyền, chứng từ mẫu, ý kiến các bộ phận và quyết định của process owner. Đầu ra thường là quy trình đích, owner, danh sách ngoại lệ và quy tắc chuyển giao.

**Cẩn trọng:** Không mặc định doanh nghiệp phải bỏ một yêu cầu nghiệp vụ hợp lệ để “đi theo chuẩn”. Nếu có nghĩa vụ kiểm soát hoặc nhu cầu kinh doanh chính đáng, cần đánh giá giải pháp tương ứng và quyết định đúng cấp.

### 2.2. Configuration gap — khoảng cách cấu hình

Phát sinh khi năng lực sản phẩm **đã được xác minh là có** nhưng cách thiết lập chưa đúng:

- ERP hỗ trợ duyệt hai cấp theo giá trị nhưng chưa bật workflow hoặc chưa gán người duyệt.
- Có thể quản lý lô và vị trí kho nhưng chức năng theo dõi chưa được thiết lập cho mặt hàng.
- Hóa đơn mua phải đối chiếu số hàng đã nhận, nhưng cấu hình hiện tại cho phép theo số đã đặt.
- Người dùng đang có nhiều quyền hơn vai trò nghiệp vụ được phê duyệt.

**Bằng chứng:** tài liệu chức năng theo phiên bản, tham số trước/sau, quyền được cấp, test case chứng minh kết quả. Phương án thường là cấu hình chuẩn có lưu phiên bản, chạy lại test và cập nhật tài liệu quản trị.

**Cẩn trọng:** Nếu để tạo “cấu hình” phải viết mã riêng hoặc can thiệp không được hỗ trợ, ghi đúng phần công sức mở rộng và rủi ro bảo trì; không tự gọi đó là đổi một tham số đơn giản.

### 2.3. Data gap — khoảng cách dữ liệu

Phát sinh từ nguồn, định nghĩa, chất lượng, tính liên kết và lịch sử của dữ liệu:

- Khách hàng hoặc nhà cung cấp có hai mã cùng định danh nhưng tài khoản ngân hàng khác nhau.
- Mặt hàng nguồn tính theo “thùng”, ERP đích tính theo “chiếc” nhưng không có hệ số quy đổi được phê duyệt.
- Số dư phải thu ở hệ thống cũ không khớp mốc chốt sổ; dữ liệu chuyển có đủ tổng nhưng gán nhầm khách.
- Bản ghi nhập kho mất liên kết với PO, lô hoặc mã vị trí; báo cáo tồn đúng tổng nhưng sai kho.

**Bằng chứng:** từ điển dữ liệu, nguồn chuẩn, profiling, bảng mapping có phiên bản, báo cáo nguồn–đích, chênh lệch theo khóa và phê duyệt của data owner. Data owner chịu trách nhiệm ý nghĩa và chất lượng dữ liệu; IT và đối tác chịu trách nhiệm phần kỹ thuật theo phân công.

**Cẩn trọng:** Nếu công cụ migration đã được giao viết theo mapping được phê duyệt nhưng thực hiện sai, đó có thể là **defect** của công cụ, không tự động là lỗi dữ liệu nguồn cần thay đổi hợp đồng.

### 2.4. Software gap — khoảng cách khả năng phần mềm

Phát sinh khi yêu cầu đã xác nhận **không thể đáp ứng qua tính năng chuẩn hoặc cấu hình được hỗ trợ** sau khi kiểm tra có bằng chứng:

- Thiếu điểm tích hợp hoặc cơ chế trao đổi trạng thái cần thiết với WMS, POS hay một hệ thống ngoài.
- Không đáp ứng quy tắc tính toán bắt buộc dù đã thử tính năng và các thiết lập liên quan.
- Thiếu cơ chế xử lý đồng thời hoặc chống xử lý hai lần khi nhận cùng mã sự kiện.
- Không có khả năng sinh đầu ra báo cáo hoặc luồng nghiệp vụ đặc thù đã được duyệt là cần thiết.

**Bằng chứng:** yêu cầu cụ thể, lý do không thể thay bằng cách làm chuẩn, phiên bản/cấu hình đã thử, kết quả PoC, xác nhận chuyên gia sản phẩm và phương án tích hợp/mở rộng. Software gap có thể cần phát triển, ứng dụng bổ sung, điều chỉnh quy trình có chấp thuận hoặc thậm chí thay lựa chọn sản phẩm.

**Không nhầm software gap với defect:** Một chức năng đã cam kết hoặc đã thiết kế để chạy đúng nhưng bị hỏng là **lỗi thực hiện** cần xử lý theo trách nhiệm dự án/hợp đồng. Không dùng từ “thiếu phần mềm” để biến lỗi phải sửa thành yêu cầu mới có phí.

## 3. Trình tự chẩn đoán từ yêu cầu đến loại gap

Một nhóm fit-gap nên dùng chuỗi câu hỏi sau cho từng requirement:

1. **Yêu cầu đã được chốt chưa?** Có owner, phạm vi pháp nhân/đơn vị, điều kiện và tiêu chí nghiệm thu? Nếu chưa, ghi **Needs clarification** và mời process owner ra quyết định.
2. **Đây là mục tiêu to-be hay chỉ là thói quen as-is?** Nếu chính sách, quy tắc hoặc điểm bàn giao chưa thống nhất, điều tra **quy trình** trước.
3. **Dữ liệu đầu vào đã chuẩn và đủ chưa?** Nếu chưa, xác định **dữ liệu** là nguyên nhân hoặc một điều kiện đang chặn, sửa rồi thử lại.
4. **Có tính năng được hỗ trợ nhưng chưa thiết lập đúng không?** Kiểm tra phiên bản, module, role, workflow, tham số và tài liệu; nếu có, thử xử lý qua **cấu hình**.
5. **Sau khi quy trình, dữ liệu và cấu hình đã được kiểm chứng, khả năng kỹ thuật có thực sự thiếu không?** Nếu có bằng chứng thì ghi **software gap**; nếu thiếu bằng chứng ghi **Unverified**, không kết luận.
6. **Có phải việc đã cam kết nhưng đang chạy sai?** Mở **defect** và giao sửa theo thiết kế/hợp đồng đã duyệt.
7. **Có nhiều nguyên nhân gốc độc lập?** Tách thành các gap có ID riêng hoặc nêu **loại chính + tác động phụ**, kèm người phụ trách và test case rõ ràng.

### 3.1. Hai phép thử phân biệt dữ liệu và cấu hình

**Thử thay dữ liệu:** Giữ nguyên hệ thống/cấu hình, chạy lại với bộ mẫu đã được data owner xác nhận. Nếu lỗi biến mất và xác minh được nguyên nhân, ưu tiên xử lý data gap. Tuy nhiên vẫn phải rà soát mapping, lịch đồng bộ và công cụ chuyển đổi nếu có.

**Thử thay cấu hình:** Giữ nguyên yêu cầu và dữ liệu, áp dụng đúng tham số chuẩn đã được chuyên gia xác nhận. Nếu kết quả đạt, có căn cứ phân loại configuration gap. Phải lưu bản trước/sau, người thao tác và kiểm thử hồi quy.

Việc chưa thấy cách cấu hình không chứng minh phần mềm thiếu chức năng; tương tự, chỉ sửa dữ liệu để bài demo chạy một lần không chứng minh quy tắc nhập liệu và quản trị master data đã bền vững.

### 3.2. Phân biệt nguyên nhân chính và tác động phụ

Ví dụ: **báo cáo tồn kho sai sau khi nhận cước mua muộn**. Các khả năng:

| Phát hiện qua kiểm tra | Phân loại hợp lý nếu đã có bằng chứng |
|---|---|
| Kế toán và mua hàng chưa thống nhất cước mua có phân bổ cho hàng đã bán hay không | **Process gap:** cần quyết định chính sách và nghiệm thu |
| Đơn giá hoặc đơn vị tính tại nguồn không chính xác | **Data gap** |
| Phương pháp định giá hoặc tài khoản liên quan đã có nhưng đặt sai | **Configuration gap** |
| API tạo ghi nhận kép sau khi gửi lại cùng tham chiếu, chức năng tích hợp bắt buộc còn thiếu | **Software/integration gap**, nếu đã chứng minh giới hạn |
| Mã tùy biến tính hai lần dù thiết kế đã yêu cầu tính một lần | **Defect**, không tự động là phần mềm gap có phí |

Một data gap có thể làm hỏng UAT và báo cáo kế toán, nhưng đó là **các tác động của cùng nguyên nhân**, không phải ba khoản phát triển độc lập. Phải gắn ID vấn đề với các test case bị ảnh hưởng để tránh tính trùng chi phí, tiến độ và trách nhiệm.

## 4. Không đánh đồng loại gap với giải pháp

| Loại được ghi | Có thể phải thực hiện tiếp | Không nên mặc định |
|---|---|---|
| **Quy trình** | Ra quyết định to-be, đổi chính sách, phân quyền, đào tạo, hoặc cấu hình theo quy trình đã duyệt | Mọi khác biệt so với chuẩn ERP đều bắt buộc nghiệp vụ phải nhượng bộ |
| **Cấu hình** | Thiết lập workflow/role, tài khoản, quyền, chạy retest và regression | Chỉ thay một cờ nên không cần phê duyệt nghiệp vụ hoặc thử lại |
| **Dữ liệu** | Chuẩn hóa, sửa nguồn, mapping, xác định owner, đối soát và vận hành dữ liệu lâu dài | Chạy ETL lại là tự động xong, không cần xác nhận số liệu |
| **Phần mềm** | Tích hợp, cài module, mở rộng, thay thiết kế, phát triển hoặc hoãn giai đoạn có kiểm soát | Luôn phải viết tùy biến ngay hoặc mọi phát sinh đều do đối tác chịu |

Nguyên tắc là **ưu tiên khả năng chuẩn và phương án bền vững**, đồng thời giữ các tiêu chí kiểm soát bắt buộc. Khi lựa chọn giải pháp, phải xem chi phí, mức tùy biến, an toàn, nâng cấp, vận hành, chuyển đổi dữ liệu và độ phủ SIT/UAT.

## 5. Lập danh mục fit-gap có thể truy vết

### 5.1. Mẫu trường bắt buộc

| Trường | Nội dung cần lưu |
|---|---|
| **Gap ID / Requirement ID** | Mã duy nhất liên kết với yêu cầu đã duyệt |
| **Quy trình và phạm vi** | P2P, O2C, R2R, pháp nhân/chi nhánh, phân hệ và các hệ thống liên quan |
| **As-is và To-be** | Cách đang làm và kết quả mong đợi; tham chiếu bản thiết kế và ngày xác nhận |
| **Trạng thái đánh giá** | Fit / Gap / Needs clarification / Unverified |
| **Loại và nguyên nhân gốc** | Quy trình / cấu hình / dữ liệu / phần mềm, giả thuyết nếu chưa chứng minh |
| **Bằng chứng** | Workshop, chứng từ, kết quả demo/PoC, ID giao dịch, log, phiên bản ERP, báo cáo |
| **Phương án và lựa chọn** | Dùng chuẩn, thay quy trình, cấu hình, dữ liệu, tích hợp, tùy biến, hoãn hoặc loại có duyệt |
| **Tác động** | Giá trị kinh doanh, kiểm soát, ngân sách, lịch, bảo mật, dữ liệu, đào tạo, hỗ trợ |
| **Người thực hiện và duyệt** | Process owner, data owner, IT, key user, PM, đối tác, cấp duyệt phạm vi |
| **Tiêu chí đóng và trạng thái** | Test case, điều kiện chấp nhận, người ký, Proposed/Approved/Implemented/Verified/Closed |

Không ghi “ERP không hỗ trợ” khi chưa biết **không hỗ trợ yêu cầu nào, trên phiên bản/cấu hình nào và đã thử bằng dữ liệu nào**.

### 5.2. Bảng ví dụ phân loại

Các dòng sau là **tình huống giả định**, không phải nhận xét đã kiểm thử đối với một sản phẩm cụ thể:

| ID | Yêu cầu hoặc phát hiện | Loại chính sau chẩn đoán | Hướng xử lý và bằng chứng |
|---|---|---|---|
| FG-01 | Hai chi nhánh áp dụng ngưỡng duyệt đơn mua khác nhau, chưa có quyết định chung | **Quy trình** | Process owner chốt ngưỡng và phân quyền theo tổ chức, cập nhật to-be |
| FG-02 | Workflow duyệt đã có nhưng chưa thiết lập vai trò phê duyệt cấp hai | **Cấu hình** | Gán role, chạy ca người được/không được duyệt, lưu cấu hình |
| FG-03 | Hai mã nhà cung cấp trùng định danh nhưng khai tài khoản khác | **Dữ liệu** | Data owner xác minh, chặn/gộp theo quy tắc và giữ lịch sử |
| FG-04 | Hệ thống ngoài cần thông báo trạng thái xuất kho gần thời gian thực; chưa kiểm tra khả năng API | **Unverified** (nghi vấn phần mềm) | Làm PoC với phiên bản/giao diện cụ thể trước khi kết luận |
| FG-05 | Cùng bản tin xuất kho gửi lại làm trừ tồn hai lần trong bản thử | **Defect hoặc software gap, chưa kết luận** | So thiết kế đã duyệt, log, khóa sự kiện và khả năng chuẩn |
| FG-06 | Kế toán và kho chưa thống nhất thời điểm ghi nhận hàng đang vận chuyển | **Quy trình** | Chốt chính sách, trách nhiệm và quy tắc cut-off rồi mới cấu hình |
| FG-07 | Tổng công nợ chuyển đúng nhưng gán sai mã khách | **Dữ liệu/mapping** nếu chứng minh nguyên nhân | Sửa mapping, nạp lại và đối soát theo từng khách |

FG-04 và FG-05 cho thấy **để trạng thái chưa xác minh là một quyết định quản trị hợp lệ**. Không ép mọi vấn đề vào bốn nhóm khi thiếu bằng chứng; các kết luận có thể thay đổi sau thử nghiệm.

## 6. Tổ chức workshop và quyết định fit-gap

### Bước 1 — Khóa đầu vào

Chuẩn bị bản as-is đã được xác nhận, quy trình to-be, yêu cầu có mức ưu tiên và tiêu chí nghiệm thu, danh mục dữ liệu, hệ thống tích hợp, chính sách kiểm soát và phạm vi pháp nhân/đơn vị. Ghi rõ **phiên bản và ngày** của từng đầu vào; làm rõ các yêu cầu đang mâu thuẫn trước khi chấm sản phẩm.

### Bước 2 — Dùng ca thử xuyên phòng ban

Thử một luồng trọn vẹn, ví dụ: yêu cầu mua → duyệt → nhận một phần → hóa đơn → công nợ → thanh toán; hoặc tạo đơn bán → kiểm tra tín dụng → xuất kho → hóa đơn → trả hàng → thu tiền. Gắn mỗi ca với **dữ liệu, vai trò, trạng thái, ngoại lệ và kết quả kế toán**. Đối tác trình diễn, key user kiểm tra thực tế, IT xác nhận kỹ thuật và data owner kiểm tra dữ liệu.

### Bước 3 — Ghi bằng chứng và phân loại

Mỗi yêu cầu có kết luận Fit, Gap hoặc chưa xác minh, cùng ảnh/log/ID chứng từ, phiên bản và người thử. Với gap, phân tích nguyên nhân theo mục 3; nếu chỉ là lỗi của cấu hình hoặc dữ liệu thử chưa đúng, phải xử lý và thử lại.

### Bước 4 — Lập phương án và đo tác động

Đánh giá ít nhất các lựa chọn phù hợp: dùng chuẩn ERP và đổi quy trình, cấu hình, làm sạch/mapping, tích hợp, phát triển hoặc hoãn có duyệt. So sánh theo **lợi ích, rủi ro kiểm soát, ngân sách, lịch đường găng, khả năng nâng cấp, vận hành và công sức kiểm thử**.

### Bước 5 — Phê duyệt đúng thẩm quyền

Process owner chốt quy tắc nghiệp vụ; data owner chốt dữ liệu; IT duyệt thiết kế kỹ thuật trong thẩm quyền; PM tổng hợp phạm vi/chi phí/lịch; sponsor/ban chỉ đạo hoặc cấp được ủy quyền phê duyệt thay đổi lớn. Đối tác có thể đề xuất phương án, nhưng **không tự phê duyệt thay đổi nghiệp vụ hay tự nghiệm thu kết quả của doanh nghiệp**.

### Bước 6 — Thực hiện, kiểm thử và đóng

Gắn từng gap được duyệt với test case và đầu ra. Thử luồng chuẩn, ngoại lệ, quyền được phép/không được phép, bản tin gửi lại, dữ liệu sai và đối soát số. Sau khi thay đổi, chạy retest/regression các phần bị ảnh hưởng. Chỉ **Closed** khi kết quả đáp ứng tiêu chí và được owner xác nhận; “đã cấu hình” hoặc “đã giao mã” chưa đủ.

## 7. Tình huống minh họa: nhận một phần và hóa đơn mua

### 7.1. Dữ kiện giả định

Một doanh nghiệp thương mại yêu cầu ERP chỉ cho ghi nhận hóa đơn nhà cung cấp **theo số hàng thực nhận và đúng đơn giá**, trừ ngoại lệ đã được phê duyệt.

| Dữ kiện | Giá trị |
|---|---:|
| PO-21 | **120 chiếc × 200.000 đồng = 24.000.000 đồng** |
| GR-21 đã nhận | **70 chiếc** |
| Số còn mở | **50 chiếc** |
| Giá trị đã nhận có thể lập hóa đơn theo chính sách | **70 × 200.000 = 14.000.000 đồng** |
| Hóa đơn thử vượt mức | **80 chiếc × 200.000 = 16.000.000 đồng** |
| Phần vượt số nhận | **10 chiếc = 2.000.000 đồng** |

Đây là ca độc lập phục vụ học phương pháp, không phải dữ liệu dự án thực tế. Cùng lúc, bộ phận mua đề nghị gộp một hồ sơ nhà cung cấp trùng định danh với tài khoản ngân hàng khác.

### 7.2. Phân tích các phát hiện

**A. Hóa đơn 80 chiếc khi mới nhận 70:** trước hết kiểm tra GR-21, chính sách hóa đơn, quyền và cấu hình. Nếu ERP có giới hạn theo số nhận nhưng chưa bật thì là **configuration gap**. Nếu đã thử các khả năng chuẩn hợp lệ mà sản phẩm không đáp ứng quy tắc bắt buộc, có thể kết luận **software gap** sau khi ghi bằng chứng. Không đổi chính sách sang lập hóa đơn theo PO để cho kết quả demo đẹp hơn.

**B. Dữ liệu GR chuyển thành 80 thay vì 70:** nếu chứng từ nguồn là 70 mà bản ghi đích thành 80, phải kiểm tra trích xuất, mapping, log và chạy lại. Sai tại nguồn/mapping có thể là **data gap**; nếu công cụ ETL không thực hiện đúng mapping đã duyệt thì mở **defect**. Không lấy dữ liệu nhận hàng sai làm bằng chứng rằng chức năng đối chiếu hóa đơn đã đáp ứng.

**C. Tranh cãi ai được duyệt vượt số nhận:** bộ phận mua cho rằng trưởng mua được cho phép vượt; kế toán cho rằng không. Đây trước hết là **process gap**: cần quyết định chính sách, thẩm quyền và cách ghi nhận ngoại lệ. Chưa nên tùy biến nút “duyệt vượt” khi quy tắc chưa được phê duyệt.

**D. Nhà cung cấp trùng định danh:** có thể là **data gap** ở master data, phải xác minh tài khoản và kiểm soát quyền trước khi chốt mã hợp lệ. Nếu yêu cầu to-be bắt buộc hệ thống ngăn tạo trùng nhưng cơ chế kiểm tra chưa có, lại cần đánh giá **configuration/software** để phòng tái diễn.

### 7.3. Test case và kết quả mong đợi

| Test case | Đầu vào | Kỳ vọng | Người xác nhận |
|---|---|---|---|
| T-21A | PO 120, GR 70, hóa đơn **70 chiếc** | Ghi được **14.000.000 đồng** với quyền duyệt đúng | Mua hàng, kế toán |
| T-21B | PO 120, GR 70, hóa đơn **80 chiếc** | Không ghi vượt **10 chiếc/2.000.000 đồng** nếu không có ngoại lệ được duyệt | Process owner/finance |
| T-21C | Xem PO sau GR-21 | Đã nhận **70**, còn mở **50**, không tự nhận thêm | Kho, key user |
| T-21D | Hồ sơ NCC cùng định danh nhưng tài khoản khác | Đưa đi xác minh theo chính sách, không tự hợp thức hóa | Data owner/kiểm soát |
| T-21E | Gửi lại cùng mã GR-21 | Không tăng tồn và không tạo phiếu nhập trùng | IT/kho |

Đối tác phải cung cấp cấu hình, phiên bản, bản ghi và log; người dùng và các owner kiểm tra theo phần trách nhiệm của họ. Một kết quả trên phiên bản thử **không được suy rộng thành khả năng của mọi ERP**.

### 7.4. Cách ghi hồ sơ sau thử nghiệm

| Mã | Kết quả đang biết | Trạng thái/loại nên ghi |
|---|---|---|
| FG-21A | Chưa thống nhất ai được duyệt vượt số nhận | **Process gap – cần quyết định** |
| FG-21B | Đã chứng minh có tham số chuẩn nhưng chưa bật | **Configuration gap – chờ thiết lập và retest** |
| FG-21C | Số nhận bị biến từ 70 thành 80 khi nạp | **Data/ETL issue – điều tra nguyên nhân** |
| FG-21D | Chưa tìm thấy cách chống nhập trùng cùng mã sự kiện | **Unverified – thử thêm trước khi kết luận software gap** |

Không biến bốn phát hiện thành “bốn tính năng cần phát triển”. Chỉ đưa phần nào vào yêu cầu thay đổi sau khi xác định rõ **nguyên nhân và phạm vi cam kết**.

## 8. Chọn phương án theo rủi ro và khả năng vận hành

Mức ưu tiên phụ thuộc ảnh hưởng đến quy trình trọng yếu, kiểm soát tài chính, bảo mật, số lượng giao dịch, dữ liệu, rủi ro cutover và công sức xử lý. Một gap ít xảy ra vẫn có thể nghiêm trọng nếu tạo thanh toán kép hoặc phân quyền trái quy định; một thay đổi giao diện thường xuyên có thể xử lý bằng đào tạo.

| Phương án | Khi nên cân nhắc | Bằng chứng cần có |
|---|---|---|
| **Dùng chuẩn, thay đổi quy trình** | Cách làm as-is không bắt buộc giữ và ERP chuẩn đạt mục tiêu | To-be được duyệt, UAT nghiệp vụ và kế hoạch đào tạo |
| **Cấu hình** | Chức năng có sẵn, thiết lập chưa đúng | Cấu hình trước/sau, test quyền và ngoại lệ |
| **Làm sạch dữ liệu/mapping** | Nguyên nhân thuộc nguồn hoặc chuyển đổi | Báo cáo đối soát được data owner ký, kiểm tra giao dịch liên quan |
| **Tích hợp/module bổ sung** | Cần luồng dữ liệu/hành vi ngoài chức năng bật sẵn | Đặc tả API, SIT lỗi và gửi lại, trách nhiệm vận hành, giấy phép |
| **Tùy biến** | Nhu cầu bắt buộc, các phương án hỗ trợ tiêu chuẩn không đáp ứng | Thiết kế, ước lượng, bảo mật, nâng cấp, kiểm thử hồi quy, SOW |
| **Hoãn hoặc loại khỏi giai đoạn** | Giá trị chưa đủ cao hoặc ràng buộc chưa sẵn sàng | Quyết định phạm vi, owner rủi ro, cách vận hành tạm thời |

**Một điểm kiểm soát bắt buộc không thể được bù bởi điểm tổng cao.** Ví dụ, một phương án rẻ nhưng có nguy cơ thanh toán hai lần không thể được coi là đạt chỉ vì giao diện thân thiện.

### Dự toán minh họa cho một software gap đã được xác nhận

Giả sử cần bổ sung giao diện trạng thái WMS:

| Công việc mới | Phép tính | Chi phí |
|---|---|---:|
| Phân tích và thiết kế | 4 ngày × 3 triệu đồng | 12 triệu đồng |
| Phát triển tích hợp | 10 ngày × 3 triệu đồng | 30 triệu đồng |
| SIT và kiểm thử lại | 5 ngày × 2 triệu đồng | 10 triệu đồng |
| Tài liệu và bàn giao | 2 ngày × 2 triệu đồng | 4 triệu đồng |
| **Tổng dự kiến** | | **56 triệu đồng** |

Các số liệu là giả định. Cần trừ công sức đã có trong hợp đồng, kiểm tra phí bên thứ ba và bảo trì, đánh giá tác động lên đường găng. Không cộng mặc định **4 + 10 + 5 + 2 = 21 ngày** thành số ngày lùi go-live vì một số việc có thể song song.

## 9. Trách nhiệm, kiểm soát và điều kiện đóng

| Vai trò | Trách nhiệm trọng tâm |
|---|---|
| **Process owner** | Chốt mục tiêu to-be, quy tắc nghiệp vụ, ưu tiên gap và nghiệm thu nghiệp vụ. |
| **Key user** | Cung cấp tình huống as-is, thử ca chuẩn/ngoại lệ, ghi bằng chứng và lỗi. |
| **Data owner** | Phê duyệt định nghĩa, nguồn chuẩn, mapping, làm sạch và đối soát dữ liệu. |
| **IT/kiến trúc/bảo mật** | Thẩm định cấu hình, tích hợp, quyền, hiệu năng, log và vận hành. |
| **Đối tác ERP** | Chứng minh năng lực theo phiên bản, đề xuất cách xử lý, xây và sửa hạng mục được duyệt. |
| **PM/PMO** | Quản lý gap register, phụ thuộc, ngân sách, lịch, CR, test case và quyết định. |
| **Sponsor/ban chỉ đạo** | Duyệt những thay đổi vượt thẩm quyền ủy quyền, mốc và rủi ro lớn. |

Chỉ đánh dấu một gap **Closed** khi có đủ:

1. Yêu cầu và phương án được phê duyệt, đúng phiên bản và phạm vi.
2. Phương án đã triển khai, có dữ liệu và cấu hình thực tế để kiểm chứng.
3. SIT/UAT bao gồm luồng chuẩn, ngoại lệ trọng yếu, quyền, số liệu và kiểm thử hồi quy liên quan.
4. Có bằng chứng trước–sau, người phụ trách sửa và người có thẩm quyền chấp nhận kết quả.
5. Hồ sơ thiết kế, mapping, phân quyền, hướng dẫn và kế hoạch cutover được cập nhật nếu bị ảnh hưởng.
6. Rủi ro còn lại có owner, hạn xử lý và quyết định chấp nhận đúng cấp.

“Đã cấu hình” hoặc “đối tác đã giao mã” chỉ là **trạng thái thực hiện**, không tự động là nghiệm thu. Giữ liên kết **requirement → gap → quyết định → triển khai → test case → sign-off** để các bên có thể truy vết về sau.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Mọi điểm khác as-is đều gọi là software gap | Tùy biến dư thừa, chi phí bảo trì cao | Rà mục tiêu to-be và phương án chuẩn trước |
| Thấy công nợ sai liền đổ cho cấu hình kế toán | Bỏ qua nguồn, mapping, ngày chốt và tích hợp | Đối soát đầu vào, giao dịch, chứng từ và log |
| Chỉ chạy demo luồng thuận lợi để chấm Fit | Bỏ sót trả hàng, quyền, tích hợp lỗi và ghi trùng | Thử luồng ngoại lệ và UAT xuyên phòng ban |
| Chưa kiểm tra phiên bản/module đã kết luận không hỗ trợ | Sai quyết định chọn sản phẩm | Xác minh cấu hình, tài liệu và PoC |
| Trộn defect với yêu cầu mới | Tính phí và giao trách nhiệm sai | Đối chiếu thiết kế, SOW và bằng chứng lỗi |
| Một data gap mở thành nhiều “gap phát triển” | Đếm trùng chi phí và tiến độ | Xác định nguyên nhân gốc, liên kết các tác động |
| Chốt gap chỉ theo đánh dấu trên bảng | Tái phát hiện lỗi ở UAT/go-live | Đóng theo test case và xác nhận có thẩm quyền |
| Chọn phương án theo giá thấp nhất | Bỏ qua rủi ro kiểm soát và vận hành | Có cổng bắt buộc về bảo mật, dữ liệu và nghiệp vụ |

## 11. Bài tập ứng dụng và tự đối chiếu

### Bài 1 — Phân loại bốn phát hiện

Một dự án khảo sát có bốn phát hiện:

1. Hai chi nhánh chưa thống nhất người duyệt đơn vượt hạn mức.
2. Chính sách duyệt hai cấp đã ký; ERP có workflow tương ứng nhưng chưa gán role cấp hai.
3. Dữ liệu vật tư nguồn thiếu hệ số đổi “thùng” thành “chiếc”, khiến số tồn đích sai.
4. Hệ thống cần nhận tín hiệu hủy đơn từ một nền tảng ngoài; PoC cho thấy bản giải pháp được đánh giá không có giao diện được hỗ trợ để đáp ứng yêu cầu đã chốt.

**Yêu cầu:** Phân loại nguyên nhân chính và chỉ ra bằng chứng cần thu thập.

**Tự đối chiếu:** (1) **Quy trình**: chính sách/biên bản được process owner duyệt. (2) **Cấu hình**: tài liệu workflow, role và kết quả thử quyền. (3) **Dữ liệu**: mapping đơn vị, hệ số do data owner phê duyệt và báo cáo đối soát. (4) có cơ sở đánh giá **phần mềm/tích hợp** nếu đã thực sự chứng minh giới hạn theo phiên bản/cấu hình, cần lưu PoC và đặc tả API; nếu chưa đủ bằng chứng thì giữ **Unverified**.

### Bài 2 — Nhận một phần, hóa đơn vượt

PO-21 đặt **120 chiếc × 200.000 đồng**; GR-21 mới nhận **70 chiếc**. Hóa đơn thử ghi **80 chiếc**, trong khi chính sách được duyệt chỉ cho lập theo hàng đã nhận, dung sai bằng 0.

**Yêu cầu:** Tính lượng còn mở, giá trị được lập và phần vượt. Làm sao phân biệt configuration gap với software gap?

**Tự đối chiếu:** Còn mở **50 chiếc**, giá trị đủ điều kiện **14.000.000 đồng**, phần vượt **10 chiếc/2.000.000 đồng**. Nếu chức năng chuẩn có sẵn nhưng chưa bật, xử lý **cấu hình** và retest. Nếu sau kiểm chứng năng lực chuẩn được hỗ trợ vẫn không đáp ứng, đánh giá **software gap** hoặc phương án khác theo thẩm quyền.

### Bài 3 — Công nợ sai nhưng nguyên nhân chưa rõ

Một khách hàng có phải thu trên ERP mới **12 triệu đồng**, trong khi số nguồn đã chốt là **10 triệu đồng**. Có hai dòng tham chiếu cùng chứng từ trên hệ thống đích, chưa biết do dữ liệu nguồn trùng hay công cụ nạp đã tạo trùng khi chạy lại.

**Yêu cầu:** Có nên lập ngay software gap và yêu cầu phát triển có phí không? Nêu thứ tự kiểm tra.

**Tự đối chiếu:** Chưa. Kiểm tra số nguồn theo mốc, bản trích xuất, mapping, khóa giao dịch, log chạy nạp và chứng từ đích. Nếu dữ liệu nguồn trùng, cần **data owner** xử lý. Nếu công cụ nạp làm sai thiết kế đã duyệt, ghi **defect**. Nếu thực sự thiếu cơ chế bắt buộc và đã chứng minh giới hạn, mới đánh giá software gap. Phải đối soát lại đúng **10 triệu đồng** trước nghiệm thu.

### Bài 4 — Chọn phương án xử lý phù hợp

Một software gap tích hợp WMS có hai phương án giả định: **A** dùng tích hợp chuẩn và đối chiếu tay cuối ngày, chi phí **20 triệu đồng**, trạng thái có thể chậm **24 giờ**; **B** phát triển giao diện gần thời gian thực, chi phí **56 triệu đồng**, thêm kiểm thử bảo mật và chống xử lý trùng. Process owner yêu cầu trạng thái xuất kho có trước lúc lập hóa đơn nhưng chưa quyết định thời gian tối đa được phép.

**Yêu cầu:** Có thể chọn A chỉ vì rẻ hơn không? Ai cần tham gia quyết định và cần kiểm tra gì?

**Tự đối chiếu:** Không. Trước hết chốt **thời điểm/cửa sổ trạng thái cần sẵn sàng để lập hóa đơn**, phương án kiểm soát khi trạng thái chậm và rủi ro nếu sai. IT kiểm chứng log, gửi lại, bảo mật, vận hành; đối tác báo phương án/chi phí và lịch; process owner/finance chấp nhận luồng nghiệp vụ; cấp có thẩm quyền phê duyệt thay đổi. Cần test xuyên phòng ban và cập nhật gap register cùng tiêu chí nghiệm thu.

## Ghi nhớ

Phân loại fit-gap đúng bắt đầu từ **yêu cầu đã chốt, dữ liệu và bằng chứng kiểm chứng được**, sau đó truy nguyên khoảng cách thuộc **quy trình, cấu hình, dữ liệu hoặc phần mềm**. Một vấn đề có thể ảnh hưởng nhiều nhóm; hãy xác định **nguyên nhân chính**, ghi các tác động phụ và sẵn sàng phân loại lại khi có chứng cứ mới. Phân biệt gap với defect và điều chưa xác minh để tránh tăng phạm vi sai. Mỗi gap cần có **owner, phương án, quyết định, ước lượng tác động, test case và chữ ký xác nhận** trước khi đóng. Đây là cơ sở kiểm soát thay đổi, giảm tùy biến không cần thiết và nối fit-gap với tích hợp, phân quyền, dữ liệu, SIT/UAT, cutover và hỗ trợ vận hành trong dự án ERP.
