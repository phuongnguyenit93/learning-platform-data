# Quyền sử dụng tài liệu, mã mở rộng và tài sản bàn giao

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quyền sở hữu**, **quyền sử dụng**, **quyền truy cập** và **việc đã nhận một bản sao** của tài sản trong dự án ERP.
2. Phân loại tài sản của nhà cung cấp có trước dự án, sản phẩm ERP lõi, mã mở rộng làm riêng, thành phần bên thứ ba, dữ liệu doanh nghiệp và các sản phẩm công việc được tạo ra trong dự án.
3. Xác định phạm vi quyền sử dụng cần thỏa thuận trong hợp đồng và **Statement of Work (SOW – bản mô tả phạm vi công việc)** để doanh nghiệp có thể vận hành, bảo trì, mở rộng và chuyển giao hệ thống.
4. Thiết lập danh mục bàn giao với phiên bản, vị trí lưu, quyền truy cập, quyền khai thác, điều kiện nghiệm thu và bằng chứng kiểm chứng.
5. Kiểm tra việc bàn giao mã nguồn, tài liệu cấu hình, tích hợp, dữ liệu, công cụ triển khai và kiến thức vận hành trong các mốc UAT, go-live, hypercare và kết thúc hợp đồng.
6. Phát hiện các rủi ro phụ thuộc đối tác như mã nguồn không thể dựng lại, thư viện không rõ giấy phép, tài khoản do đối tác nắm giữ hoặc quyền sử dụng chấm dứt khi hợp đồng hỗ trợ hết hạn.

Bài thuộc chương **Phạm vi đối tác** của **ERP_IMPLEMENTATION**. Trong dự án lập kế hoạch và triển khai ERP, quyền đối với tài sản bàn giao cần được thỏa thuận ngay từ bước lựa chọn giải pháp và xác lập phạm vi đối tác. Các quyền này ảnh hưởng trực tiếp đến khảo sát fit-gap, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và khả năng vận hành sau khi đối tác rút khỏi dự án.

## 1. Vì sao “đã bàn giao” chưa chắc có thể sử dụng lâu dài?

Giả sử doanh nghiệp thuê đối tác triển khai ERP, xây thêm một chức năng tự động phân bổ đơn hàng theo kho. Đối tác gửi một tệp cài đặt, một bản PDF hướng dẫn sử dụng và xác nhận công việc hoàn thành. Sáu tháng sau, doanh nghiệp cần thay đổi quy tắc phân bổ nhưng đối tác cũ không còn hỗ trợ.

Lúc này có ít nhất bốn câu hỏi khác nhau:

- **Có tài sản hay chưa?** Doanh nghiệp có giữ mã nguồn, cấu hình, bản cài đặt, bản tài liệu và dữ liệu cần thiết không?
- **Có sử dụng hợp pháp được không?** Thỏa thuận có cho phép cài trên môi trường kiểm thử, sử dụng ở chi nhánh mới, sao lưu hoặc giao cho đơn vị bảo trì khác không?
- **Có tự duy trì được không?** Mã có dựng lại được, phụ thuộc thư viện và thông số có đầy đủ, có tài khoản và hướng dẫn triển khai không?
- **Có bằng chứng nghiệm thu không?** Đã kiểm thử, đối soát, xác nhận phiên bản và nhận bàn giao theo tiêu chí hay chỉ nhận đường dẫn tải?

Một câu “bàn giao toàn bộ tài sản” trong SOW thường **quá chung** để giải quyết đủ những câu hỏi ấy.

> **Nguyên tắc:** mỗi tài sản bàn giao cần xác định **nó là gì**, **thuộc quyền của ai**, **doanh nghiệp được làm gì với nó**, **nhận dưới dạng nào**, **dùng được trong phạm vi nào**, **ai xác nhận đạt**, và **điều gì xảy ra khi thay đổi hoặc chấm dứt đối tác**.

Các quy định về quyền tác giả, chuyển giao quyền, bí mật kinh doanh và dữ liệu có thể khác nhau theo pháp luật và hợp đồng áp dụng. Không nên suy luận rằng cứ trả tiền triển khai là doanh nghiệp tự động sở hữu mã nguồn, hay cứ nhận được một tệp là có quyền sao chép, sửa đổi và cấp cho bên thứ ba. Điều khoản cụ thể cần được bộ phận pháp chế hoặc người có chuyên môn phù hợp rà soát.

## 2. Phân biệt bốn quyền và trạng thái tài sản

| Khái niệm | Ý nghĩa trong dự án ERP | Ví dụ và giới hạn |
|---|---|---|
| **Quyền sở hữu hoặc quyền đối với tài sản trí tuệ** | Xác định chủ thể có những quyền được pháp luật và hợp đồng công nhận đối với tác phẩm, phần mềm hoặc tài sản liên quan | Đối tác có thể vẫn nắm quyền với nền tảng đã phát triển từ trước; dự án có thể thỏa thuận quyền đối với mã tạo mới. |
| **Quyền sử dụng theo giấy phép** (*license*) | Xác định các hành vi được phép như chạy, sao chép, sửa đổi, phân phối nội bộ hoặc cho nhà thầu phụ sử dụng | Doanh nghiệp có thể được quyền sử dụng nội bộ lâu dài nhưng không được thương mại hóa thành sản phẩm bán lại. |
| **Quyền truy cập và quản trị** | Khả năng thực tế truy cập repository, môi trường, tài khoản, tài liệu hoặc công cụ | Có quyền đăng nhập repository để xem mã chưa chắc có quyền sửa, sao chép hoặc sử dụng mã; có giấy phép cũng chưa chắc đã được cấp tài khoản. |
| **Trạng thái đã bàn giao và chấp nhận** | Đã nhận đúng vật phẩm/phiên bản, kiểm tra sử dụng được, có biên bản và người nhận | Nhận một bản zip là bàn giao vật lý; dựng được phiên bản, có giấy phép phù hợp và được chủ phụ trách ký mới đáp ứng đầy đủ tiêu chí nghiệm thu đã thỏa thuận. |

Các khái niệm liên hệ chặt chẽ nhưng không thay thế cho nhau. Để có khả năng tiếp tục vận hành khi đổi đối tác, doanh nghiệp thường cần **đồng thời** quyền khai thác hợp lệ, bản bàn giao đầy đủ và năng lực kỹ thuật/nhân sự tiếp nhận.

### 2.1. Những cụm từ dễ gây hiểu nhầm

- **“Toàn bộ source code thuộc về khách hàng”:** source code nào? ERP lõi, mã tích hợp, mã tùy biến, công cụ chung của đối tác hay thành phần bên thứ ba? Cần liệt kê ranh giới.
- **“Được quyền sử dụng vĩnh viễn”:** có phụ thuộc vào loại giấy phép, thời hạn hỗ trợ, thanh toán, phạm vi pháp nhân, số lượng môi trường hoặc chấm dứt hợp đồng không?
- **“Không giới hạn số người dùng”:** có áp dụng cho phần mềm ERP lõi, add-on, API, thư viện và môi trường dự phòng không? Các lớp giấy phép có thể khác nhau.
- **“Đã nhận tài liệu”:** tài liệu còn chỉnh sửa được và khớp phiên bản đang chạy không? Có ghi rõ người duy trì sau bàn giao không?
- **“Có quyền thay nhà cung cấp”:** có quyền cho nhà thầu mới xem và sử dụng tài liệu, mã, môi trường, dữ liệu để bảo trì không? Có hạn chế bảo mật hoặc quyền của bên thứ ba không?

Cần đổi mỗi phát biểu chung thành **quyền cụ thể, phạm vi, điều kiện và bằng chứng thực hiện**.

## 3. Phân loại tài sản để không đòi hoặc cấp nhầm quyền

Trước khi soạn điều khoản, phân loại nguồn gốc và vai trò của tài sản:

| Nhóm tài sản | Ví dụ | Cách xác định quyền trong SOW/hợp đồng |
|---|---|---|
| **Sản phẩm ERP lõi** | Mã và module chuẩn của nhà sản xuất ERP | Thường chịu giấy phép sản phẩm riêng; xác định phạm vi sử dụng, bảo trì, nâng cấp và những giới hạn đối với mã lõi. |
| **Tài sản có trước của đối tác** (*background IP*) | Framework tích hợp, template dự án, thư viện tiện ích, bộ công cụ triển khai được đối tác phát triển trước | Đối tác có thể giữ quyền; doanh nghiệp cần đủ giấy phép để sử dụng các thành phần gắn với giải pháp đã bàn giao. |
| **Tài sản tạo riêng trong dự án** (*foreground/project IP*) | Module bổ sung theo yêu cầu, script đối soát, API mapping, báo cáo riêng | Thỏa thuận rõ quyền sở hữu hoặc quyền sử dụng, sửa đổi và chuyển giao theo từng loại, không suy luận từ tên hạng mục. |
| **Thành phần bên thứ ba** | Thư viện mã nguồn mở, SDK, công cụ thương mại, add-on khác | Tuân thủ giấy phép thực tế; làm rõ nghĩa vụ thông báo, mã nguồn, phí, bảo hành và giới hạn phân phối/khai thác. |
| **Dữ liệu doanh nghiệp và dữ liệu nghiệp vụ** | Khách hàng, nhà cung cấp, hóa đơn, số dư, giao dịch, dữ liệu chủ | Xác định quyền kiểm soát, tiếp cận, xuất, đối soát, lưu trữ, xử lý và xóa/trả dữ liệu theo thỏa thuận và quy định áp dụng. |
| **Tài liệu triển khai** | AS-IS/TO-BE, fit-gap, thiết kế giải pháp, mapping dữ liệu, đặc tả tích hợp | Ghi rõ ai được sao chép, chỉnh sửa, cập nhật và chia sẻ nội bộ/cho đối tác bảo trì tiếp theo. |
| **Tài sản cấu hình và vận hành** | Cấu hình workflow, ma trận vai trò, tập tham số, script triển khai, dashboard giám sát | Xác định định dạng xuất, cách khôi phục, nơi lưu chuẩn, trách nhiệm cập nhật và quyền thực hiện thay đổi. |
| **Bằng chứng kiểm thử và nghiệm thu** | Kịch bản SIT/UAT, lỗi, log đối soát, biên bản cutover | Cần quyền lưu giữ, tra cứu, dùng lại khi nâng cấp, kiểm toán và bàn giao hỗ trợ; bảo vệ dữ liệu nhạy cảm trong bằng chứng. |

Một hạng mục có thể chứa **nhiều nhóm quyền**. Ví dụ một module tích hợp mới gồm mã do đối tác viết, SDK thương mại của nhà sản xuất ERP, một thư viện nguồn mở và dữ liệu doanh nghiệp. Không thể gán toàn bộ gói này vào một câu “khách hàng sở hữu tất cả” rồi bỏ qua quyền của các chủ sở hữu khác.

### 3.1. Background IP và foreground IP

**Background IP** là tài sản hoặc quyền đã có trước hoặc phát triển độc lập với dự án, theo định nghĩa các bên thống nhất. **Foreground IP** là sản phẩm được tạo ra khi thực hiện phạm vi dự án. Tuy nhiên, phân loại này **không tự quyết định ai sở hữu**: quyền phải được xác định theo thỏa thuận và quy định áp dụng.

Ví dụ: đối tác dùng công cụ tạo API của họ (background IP) để viết bộ mapping hóa đơn riêng cho khách hàng (foreground). Doanh nghiệp có thể không cần sở hữu công cụ tạo API, nhưng **cần quyền và điều kiện vận hành đủ rộng** để sử dụng bộ mapping đã bàn giao, sửa lỗi, kiểm thử và bảo trì khi không còn thuê đối tác cũ. Nếu bộ mapping chỉ chạy khi còn gia hạn công cụ của đối tác, phụ thuộc ấy phải được công bố và chấp nhận trước khi ký.

## 4. Mô tả quyền sử dụng theo từng hành vi thực tế

Thay vì chỉ ghi “được sử dụng cho mục đích nội bộ”, hãy rà các quyền mà dự án sẽ cần ở vòng đời ERP:

| Hành vi cần xem xét | Ví dụ nhu cầu thực tế | Điểm phải quy định |
|---|---|---|
| **Chạy/vận hành** | Vận hành module tùy biến trên production | Môi trường, pháp nhân, địa điểm, số người dùng, thời hạn, điều kiện cấp phép. |
| **Sao chép và sao lưu** | Sao lưu gói triển khai, tạo bản phục hồi và bản dùng cho DR | Có được tạo bản sao cần thiết cho kiểm thử/khôi phục không; yêu cầu bảo mật và phạm vi bản sao. |
| **Chỉnh sửa và tạo bản phái sinh** | Điều chỉnh quy tắc phân bổ đơn, thay trường trong mapping | Ai được sửa, giới hạn nào, có cần công cụ/giấy phép khác, trách nhiệm bảo hành khi đã sửa. |
| **Tích hợp và sử dụng API** | Kết nối ERP với WMS, CRM, ngân hàng hoặc e-invoice | Quyền gọi API, phát triển connector, giới hạn license/quota, xử lý thông tin xác thực. |
| **Sử dụng tại pháp nhân/chi nhánh mới** | Mở thêm công ty con hoặc kho | Có bao gồm công ty liên kết, chi nhánh, các công ty mới mua lại không; phí hoặc thủ tục bổ sung. |
| **Cho bên hỗ trợ tiếp cận** | Thuê nhà thầu khác bảo trì module sau go-live | Cho phép đối tác bảo trì tiếp theo truy cập/sao chép/sửa trong phạm vi được ủy quyền; ràng buộc bảo mật. |
| **Đào tạo và tài liệu nội bộ** | Dùng tài liệu quy trình, ảnh màn hình, kịch bản UAT cho nhân viên mới | Quyền sao chép, dịch, chỉnh sửa và lưu tại kho tri thức của doanh nghiệp. |
| **Tiếp tục sử dụng khi kết thúc dịch vụ** | Chấm dứt hợp đồng hỗ trợ triển khai, vẫn vận hành ERP | Phân biệt việc hết hạn hợp đồng dịch vụ với các giấy phép phần mềm, mã mở rộng và quyền dữ liệu; xác định quyền nào còn hiệu lực. |
| **Di chuyển sang nhà cung cấp/môi trường khác** | Chuyển đối tác bảo trì, đổi hosting hoặc nâng cấp ERP | Điều kiện xuất dữ liệu, lấy mã, chuyển cấu hình, tài liệu, công cụ và phí hỗ trợ chuyển giao. |

Các điều khoản cần xác định **thời hạn**, **phạm vi lãnh thổ**, **pháp nhân được sử dụng**, **môi trường**, **số lượng/khối lượng**, **quyền sửa**, **quyền cho đơn vị được ủy quyền dùng**, và **các ngoại lệ**. Quyền không thể rộng hơn quyền hợp pháp mà đối tác thực sự có.

### 4.1. Vì sao cần quyền cho đơn vị bảo trì tiếp theo?

Trong vòng đời ERP, doanh nghiệp có thể đổi đối tác triển khai, thuê công ty an ninh đánh giá, hoặc thuê nhà tích hợp mới để bổ sung hệ thống kho. Nếu tài liệu và mã mở rộng chỉ được phép dùng bởi “khách hàng và đối tác ban đầu”, nhà thầu mới có thể không đủ quyền làm việc.

Một thỏa thuận khả thi có thể xác định **nhà thầu do khách hàng ủy quyền** được truy cập và sử dụng tài sản **chỉ để thực hiện công việc cho khách hàng**, chịu nghĩa vụ bảo mật, tuân thủ giới hạn giấy phép bên thứ ba và không được tái sử dụng cho khách hàng khác. Cần thống nhất quyền này trước khi chọn giải pháp, bởi đối tác hiện tại có thể không phải chủ sở hữu mọi thành phần.

### 4.2. Đối với ERP SaaS

Doanh nghiệp sử dụng ERP SaaS thường **không nhận mã nguồn sản phẩm lõi**. Điều quan trọng là làm rõ những gì doanh nghiệp có quyền lấy và duy trì: cấu hình được hỗ trợ, dữ liệu và tệp đính kèm, workflow, các phần mở rộng do dự án tạo ra, giao diện tích hợp, hướng dẫn API và nhật ký cần phục vụ vận hành. Quyền xuất/di chuyển dữ liệu phải được đối chiếu với điều khoản dịch vụ SaaS.

Tránh đặt yêu cầu bàn giao “toàn bộ mã nguồn ERP lõi” nếu giấy phép sản phẩm không cho phép. Thay vào đó, cần **quyền sử dụng đúng mục đích**, **năng lực chuyển đổi nhà cung cấp** và **đường đi hỗ trợ hợp lệ** với sản phẩm được chọn.

## 5. Danh mục tài sản bàn giao: phải có mã định danh và bằng chứng

SOW cần chứa hoặc tham chiếu một **danh mục bàn giao được kiểm soát phiên bản**. Một danh sách chỉ ghi “tài liệu thiết kế, mã nguồn, hướng dẫn sử dụng” rất khó nghiệm thu vì không biết mỗi mục gồm gì.

Mẫu trường nên có:

| Trường | Nội dung cần điền |
|---|---|
| **Mã tài sản/đầu ra** | ID duy nhất, tên, nhóm tài sản, đầu việc trong SOW và quy trình liên quan. |
| **Nguồn gốc và quyền** | Do khách hàng cung cấp, đối tác tạo mới, có sẵn, hay bên thứ ba; ai nắm quyền, giấy phép/điều khoản áp dụng. |
| **Phiên bản/baseline** | Số phiên bản, tag/commit hoặc ngày chốt, hệ thống ERP và phiên bản tương thích. |
| **Định dạng** | PDF và nguồn chỉnh sửa (nếu áp dụng); file cấu hình; source code; gói triển khai; dữ liệu xuất; sơ đồ. |
| **Vị trí chuẩn và người giữ** | Repository/thư mục do doanh nghiệp kiểm soát, tài khoản sở hữu, đầu mối quản lý. |
| **Quyền sử dụng cụ thể** | Chạy, sao chép, sửa, bảo trì, chia sẻ cho nhà thầu được ủy quyền, môi trường và thời hạn. |
| **Điều kiện nghiệm thu** | Cách kiểm tra tài sản có đầy đủ, đúng phiên bản và sử dụng được; người ký nhận. |
| **Phụ thuộc/ngoại lệ** | SDK, công cụ build, license ngoài, API, môi trường, dữ liệu mẫu, thông tin không được chia sẻ. |
| **Hỗ trợ và cập nhật** | Ai sửa lỗi, bảo trì tài liệu, thời hạn bảo hành/hypercare và trách nhiệm khi thay phiên bản. |

### 5.1. Danh mục minh họa

Đây là **ví dụ giả định** cho một phạm vi mua hàng–kho–kế toán:

| ID | Tài sản | Định dạng và mức bàn giao | Người kiểm tra | Bằng chứng chấp nhận |
|---|---|---|---|---|
| DOC-01 | Quy trình mua hàng → nhận kho → đối chiếu hóa đơn | Sơ đồ chỉnh sửa được + bản duyệt PDF | Chủ quy trình mua, kho, kế toán | Các bước, vai trò và ngoại lệ đã được xác nhận |
| CFG-02 | Workflow phê duyệt và ma trận quyền | Bản xuất cấu hình, phiên bản, bảng vai trò | Chủ quy trình + IT/bảo mật | Kiểm thử quyền được phép/bị từ chối đạt |
| CODE-03 | Connector nhận hóa đơn | Source, dependency, tag, hướng dẫn build và triển khai, giấy phép liên quan | IT/tích hợp | Build và chạy kiểm thử tích hợp từ tài sản bàn giao |
| DATA-04 | Ánh xạ và đối soát dữ liệu đầu kỳ | File mapping, quy tắc kiểm tra, báo cáo sai lệch | Chủ dữ liệu + kế toán/kho | Số lượng, giá trị và trạng thái khớp tiêu chí đã duyệt |
| TEST-05 | Kịch bản SIT/UAT và hồ sơ lỗi | Bảng kịch bản, bằng chứng, phiên bản và kết quả | Key user, chủ quy trình | Kịch bản trọng yếu đạt, tồn đọng có quyết định |
| OPS-06 | Runbook vận hành và xử lý lỗi đồng bộ | Tài liệu chỉnh sửa được, sơ đồ giám sát, quy trình khôi phục | IT/vận hành | Đội nhận bàn giao xử lý được tình huống thử |
| CUT-07 | Cutover plan và bản ghi diễn tập | Checklist chốt dữ liệu, thời điểm, điểm go/no-go | Quản lý dự án, chủ nghiệp vụ, IT | Diễn tập và kiểm tra sau chuyển đổi có ký nhận |

Mỗi mục cần bổ sung thông tin **quyền và giấy phép** trong danh mục thật; bảng trên chỉ minh họa đầu ra và người nghiệm thu. Một danh mục có mã, phiên bản và bằng chứng giúp truy ngược từ yêu cầu nghiệp vụ đến sản phẩm bàn giao và phát hiện sớm phần thiếu.

## 6. Quyền và tiêu chí bàn giao mã mở rộng

“Mã mở rộng” trong ERP có thể là **extension**, plugin, add-on, báo cáo tùy biến, script chuyển dữ liệu, connector tích hợp, công cụ tự động kiểm thử hoặc workflow được viết bằng mã. Một số tùy chỉnh chỉ là cấu hình trong giao diện ERP; một số chỉ được phát triển qua nền tảng/SDK riêng.

### 6.1. Tối thiểu phải biết mã nào được bàn giao

Đối với từng module hoặc connector, cần trả lời:

1. Tên module, chức năng nghiệp vụ, phiên bản và hệ thống ERP tương thích là gì?
2. Phần nào do đối tác phát triển riêng, phần nào là mã có trước hoặc thành phần thứ ba?
3. Doanh nghiệp được nhận **source code** hay chỉ gói chạy? Có quyền bảo trì và chỉnh sửa bằng đối tác khác không?
4. Có thể **dựng lại và triển khai** từ source trên môi trường được cấp phép không?
5. Cần SDK, bộ công cụ, khóa bản quyền, thư viện, dịch vụ ngoài hoặc quyền truy cập nào?
6. Nếu ERP được nâng cấp, ai đánh giá tính tương thích, sửa và kiểm thử hồi quy?
7. Quyền sử dụng có tiếp tục sau khi chấm dứt SOW/hợp đồng hỗ trợ hay không?

Không tự động yêu cầu mã nguồn của ERP lõi, SDK đóng hoặc thư viện bên thứ ba nếu đối tác không có quyền cung cấp chúng. SOW phải xác định **thành phần không thể bàn giao**, cách thức truy cập hợp lệ, phí và phụ thuộc đi kèm.

### 6.2. Bộ bàn giao để đội khác có thể tiếp tục bảo trì

Nếu hợp đồng yêu cầu bàn giao mã nguồn, tiêu chí tối thiểu có thể gồm:

| Thành phần | Cách kiểm chứng |
|---|---|
| Repository và lịch sử theo phạm vi thỏa thuận | Doanh nghiệp truy cập được nhánh/tag chính thức; có mã phiên bản, release note và danh sách module. |
| Cấu trúc, hướng dẫn build và triển khai | Kỹ sư tiếp nhận dựng được bản từ tag bàn giao trên môi trường được cấp phép. |
| Danh sách dependency và giấy phép | Có phiên bản thư viện, nguồn lấy, quyền dùng và các điều kiện cần tuân thủ. |
| Tham số cấu hình và biến môi trường | Có mô tả biến, ví dụ cấu hình không chứa bí mật, cách cấp bí mật qua hệ thống được kiểm soát. |
| Script cấu hình, database migration và rollback | Mô tả thứ tự chạy, tiền điều kiện, sao lưu và phương án phục hồi trong phạm vi hỗ trợ. |
| Test tự động và kịch bản hồi quy | Có hướng dẫn chạy và kết quả trên phiên bản bàn giao. |
| Kiến trúc, luồng dữ liệu và điểm giám sát | Đội mới biết giao dịch đi qua đâu, cách phát hiện và xử lý lỗi. |
| Danh sách lỗi và giới hạn đã biết | Có mức độ ảnh hưởng, giải pháp tạm và kế hoạch xử lý sau nghiệm thu. |
| Quyền sửa và bảo trì | Thỏa thuận cho phép người được ủy quyền thay đổi, kiểm thử và triển khai đúng phạm vi. |

### 6.3. Quy trình kiểm chứng một bản bàn giao mã

Ví dụ **CODE-03** là connector hóa đơn. Không chỉ kiểm tra file có mặt mà nên thực hiện một lần thử tiếp nhận:

1. Truy cập repository do doanh nghiệp quản lý hoặc có quyền nhận bản sao theo hợp đồng.
2. Xác định tag phiên bản và gói dependency đã công bố.
3. Chuẩn bị môi trường build được cấp phép theo hướng dẫn.
4. Dựng gói và so sánh định danh phiên bản với bản dự kiến chạy; nếu build không tái lập hoàn toàn, tài liệu phải nêu nguyên nhân và cách đối chiếu chức năng.
5. Chạy kiểm thử giao dịch hợp lệ, dữ liệu sai, lỗi mạng, gửi lại và chống ghi trùng.
6. Triển khai trên môi trường kiểm thử bằng quyền được cấp; đánh giá tài liệu khôi phục khi lỗi.
7. Xác nhận đội nội bộ hoặc nhà thầu được phép bảo trì có thể cập nhật connector sau khi chuyển giao.

Không đưa mật khẩu, private key, token API hay dữ liệu cá nhân thật vào repository/bộ tài liệu bàn giao. Bàn giao **cơ chế quản lý bí mật, quyền quản trị, thủ tục cấp/thu hồi và cách tạo cấu hình an toàn**; chuyển giao thông tin nhạy cảm qua kênh phù hợp và thay khóa khi cần.

### 6.4. Phần mở rộng phụ thuộc ERP gốc

Quyền được sửa mã extension **không đồng nghĩa** có quyền sửa trực tiếp ERP lõi. Tùy chỉnh tác động vào cấu trúc nội bộ không được nhà sản xuất hỗ trợ có thể làm mất khả năng nâng cấp hoặc hỗ trợ. SOW nên yêu cầu:

- Liệt kê API/extension point được hỗ trợ và khác biệt so với tiêu chuẩn.
- Ghi nhận vị trí tùy biến, lý do fit-gap và người phê duyệt.
- Nêu các phiên bản tương thích, quy trình nâng cấp và kiểm thử hồi quy.
- Mô tả chi phí dự kiến và trách nhiệm xử lý khi ERP lõi thay đổi.
- Bàn giao đủ kiến thức để bảo trì phần mở rộng mà không cần sao chép trái phép phần mềm lõi.

## 7. Giấy phép bên thứ ba và nguồn mở

Một giải pháp ERP có thể chứa thành phần nguồn mở và thương mại. **Mã nguồn mở không có nghĩa là không có điều kiện sử dụng**; mỗi giấy phép có thể đặt ra yêu cầu khác nhau khi sao chép, sửa đổi hoặc phân phối phần mềm.

Đối tác cần cung cấp danh sách thành phần phụ thuộc thích hợp, thường gồm tên, phiên bản, nhà cung cấp/nguồn, loại giấy phép, cách sử dụng và nghĩa vụ liên quan. Có thể dùng danh sách thành phần phần mềm (*Software Bill of Materials – SBOM*) khi phù hợp với công cụ và độ phức tạp dự án.

| Vấn đề | Câu hỏi cần xác minh |
|---|---|
| Thành phần thương mại | Giấy phép do ai mua, còn hiệu lực bao lâu, tính theo máy chủ/người dùng/giao dịch nào và có được chuyển cho bên bảo trì không? |
| Thư viện mã nguồn mở | Giấy phép cụ thể là gì, có yêu cầu giữ thông báo bản quyền, cung cấp mã hoặc điều kiện phân phối nào không? |
| SDK hoặc API của nhà sản xuất ERP | Có được dùng để phát triển/bảo trì extension trên môi trường được cấp phép không? Có giới hạn tải hoặc quyền phân phối không? |
| Mã đối tác có trước | Đối tác có quyền cấp cho khách hàng quyền sử dụng cần thiết và quyền cho nhà thầu tiếp cận không? |
| Thành phần do nhà thầu phụ phát triển | Đối tác chính đã nhận đủ quyền từ nhà thầu phụ để thực hiện nghĩa vụ bàn giao hay chưa? |
| Thành phần dừng hỗ trợ | Có phương án cập nhật, thay thế và kiểm thử tác động đối với giải pháp ERP không? |

Nên yêu cầu **kiểm tra nguồn gốc và giấy phép trước khi đưa dependency vào môi trường triển khai**; tài sản có rủi ro pháp lý hoặc không có đường bảo trì cần được xử lý trong thiết kế, không để đến khi kết thúc hợp đồng mới phát hiện.

## 8. Quyền sử dụng tài liệu và tri thức vận hành

Bộ tài liệu có thể là điều kiện quan trọng nhất để tiếp tục hoạt động khi đổi đối tác. Cần phân biệt ba loại:

- **Tài liệu dùng để quyết định:** phạm vi, quy trình hiện tại/đích, fit-gap, quyết định thiết kế, ngoại lệ được chấp thuận, kiến trúc tích hợp.
- **Tài liệu dùng để thực hiện:** hướng dẫn người dùng, ma trận vai trò, mapping dữ liệu, kịch bản SIT/UAT, hướng dẫn cutover, quy trình vận hành.
- **Tài liệu dùng để bảo trì và cải tiến:** cấu trúc cấu hình/mã, version compatibility, troubleshooting, runbook, backup/restore, nhật ký thay đổi, danh sách vấn đề tồn đọng và hướng dẫn bàn giao đối tác mới.

### 8.1. Định dạng và quyền chỉnh sửa

Một bản PDF có thể thuận tiện cho phê duyệt, nhưng tài liệu còn được dùng để cập nhật khi doanh nghiệp mở chi nhánh hoặc thay quy trình. SOW nên ghi rõ tài liệu nào **phải có bản gốc chỉnh sửa được** và định dạng mở/được doanh nghiệp sử dụng hợp lệ, ví dụ sơ đồ có thể sửa, bảng mapping, ma trận quyền và văn bản hướng dẫn.

Không phải mọi file do đối tác tạo đều được phép chia sẻ công khai. Doanh nghiệp cần quyền thích hợp để **sao chép, chỉnh sửa, lưu trữ và cho nhân sự hoặc đối tác được ủy quyền tham khảo nhằm vận hành hệ thống**, đồng thời bảo vệ tài liệu bí mật của đối tác và dữ liệu nhạy cảm của doanh nghiệp.

### 8.2. Tài liệu phải khớp hệ thống đã nghiệm thu

Tài liệu viết ở tuần phân tích có thể không còn đúng sau khi thay đổi cấu hình. Điều kiện chấp nhận cần yêu cầu:

- Có version/baseline và thời điểm cập nhật.
- Liên kết với yêu cầu, quyết định fit-gap hoặc cấu hình tương ứng.
- Mô tả nghiệp vụ đang chạy trên môi trường mục tiêu.
- Ghi rõ thay đổi đã phê duyệt và danh sách ngoại lệ/tồn đọng.
- Có người nhận bàn giao xác nhận **thực hiện được** theo tài liệu.

Ví dụ: tài liệu “hóa đơn lỗi thì chạy lại API” chưa đủ nếu không nói cách kiểm tra trạng thái hóa đơn đã được ghi trong ERP, bởi gửi lại không kiểm soát có thể tạo chứng từ trùng.

## 9. Dữ liệu doanh nghiệp: quyền tiếp cận, đối soát và rời hệ thống

Dữ liệu nghiệp vụ cần được quản trị theo hợp đồng dịch vụ, yêu cầu bảo mật và pháp luật áp dụng; không nên đồng nhất dữ liệu với quyền sở hữu mã nguồn. Mục tiêu trong SOW là bảo đảm doanh nghiệp **có thể sử dụng, kiểm chứng, xuất và tiếp tục xử lý dữ liệu của mình** ở mức cần thiết và được phép.

Những điểm phải rõ:

1. **Danh mục dữ liệu:** dữ liệu chủ, giao dịch mở, lịch sử cần thiết, số dư, tệp đính kèm, metadata, log được phép lấy và dữ liệu do hệ thống phát sinh.
2. **Phạm vi xuất:** bảng/trường, trạng thái giao dịch, liên kết khóa, mốc thời gian, chứng từ đính kèm, mã tổ chức và mã tham chiếu.
3. **Định dạng và cách nhận:** API, cơ chế xuất có cấu trúc, định dạng có tài liệu, mã hóa và phương thức chuyển an toàn.
4. **Khả năng đối soát:** số lượng, tổng giá trị, quan hệ giữa bản ghi, trạng thái chứng từ và danh sách sai lệch.
5. **Thời hạn và trách nhiệm:** ai chuẩn bị và xác nhận dữ liệu, thời gian cung cấp khi kết thúc hợp đồng, chi phí, hỗ trợ kiểm tra và cơ chế xử lý lỗi.
6. **Trả/xóa dữ liệu:** điều kiện truy cập khi kết thúc, thủ tục xóa phù hợp, chứng từ xác nhận và ngoại lệ lưu giữ bắt buộc nếu có.
7. **Quyền của bên xử lý:** giới hạn sử dụng dữ liệu của khách hàng, yêu cầu với nhà thầu phụ, mục đích xử lý, kiểm soát truy cập và bảo mật.

Đối với chuyển dữ liệu ERP, **“xuất đủ số dòng” không chứng minh dữ liệu chính xác**. Có thể thiếu đơn vị tính, trạng thái phiếu, quan hệ giữa hóa đơn và đơn mua, hoặc phân bổ tồn kho theo kho/chi nhánh. Phải nghiệm thu khả năng chuyển và **đối soát dữ liệu** bằng những tiêu chí nghiệp vụ đã thống nhất.

## 10. Bàn giao quyền kiểm soát môi trường và công cụ vận hành

Một tình trạng phụ thuộc thường gặp: code và tài liệu đã được gửi cho doanh nghiệp nhưng repository, domain tích hợp, hệ thống CI/CD, backup, tài khoản quản trị hoặc bộ lưu bí mật vẫn nằm trong tài khoản của đối tác.

### 10.1. Kiểm tra quyền quản trị và quyền duy trì

| Thành phần | Bằng chứng cần có khi nhận bàn giao |
|---|---|
| Repository mã/cấu hình | Tài khoản tổ chức của doanh nghiệp có quyền đúng mức; tag và lịch sử theo phạm vi được chấp thuận; sao lưu hoặc bản xuất khả dụng. |
| Môi trường dev/test/prod | Danh sách tài nguyên, người quản lý, cách cấp quyền, sơ đồ kết nối và trách nhiệm chi phí. |
| Hệ thống CI/CD | Quyền quản lý pipeline, version runner/tool, quy trình duyệt phát hành và cách triển khai/hồi phục. |
| Dịch vụ tích hợp, queue, API gateway | Sơ đồ luồng, quota, quyền truy cập, dashboard, cảnh báo, cách gửi lại an toàn và trách nhiệm vận hành. |
| Cơ chế quản lý bí mật | Chủ sở hữu kho bí mật, quyền tối thiểu, quy trình xoay vòng credential và audit; không để mật khẩu trong tài liệu chung. |
| Sao lưu và khôi phục | Phạm vi backup, tần suất, người quản trị, bản diễn tập khôi phục và giới hạn RTO/RPO theo dịch vụ. |
| Giám sát và hỗ trợ | Dashboard, đầu mối sự cố, phân loại lỗi, SLA, danh sách sự cố đã biết và hướng dẫn escalation. |
| License / tài khoản dịch vụ | Bằng chứng quyền sử dụng, chủ tài khoản, ngày hết hạn, chi phí gia hạn và quy trình thay đầu mối. |

**Bàn giao quyền kiểm soát** thường cần đổi chủ sở hữu workspace hoặc cấp quyền cho tài khoản của doanh nghiệp; không nên chỉ gửi mật khẩu tài khoản cá nhân của nhân viên đối tác. Sau khi quyền doanh nghiệp được xác nhận và phương án rollback sẵn sàng, quản trị viên cần **thu hồi hoặc giảm quyền của đối tác không còn nhiệm vụ**, theo quy trình và quyền phê duyệt được thống nhất.

### 10.2. Bảo vệ bí mật và dữ liệu nhạy cảm khi bàn giao

- Không đặt API key, private key, token, mật khẩu, chuỗi kết nối chứa secret trong source, tài liệu hay tập tin bàn giao không được bảo vệ.
- Không dùng tài khoản chung không truy vết được để đại diện cho người hoặc hệ thống.
- Không chuyển bản dữ liệu sản xuất chứa thông tin nhạy cảm vào môi trường ngoài phạm vi được phê duyệt; dùng dữ liệu giả lập/ẩn danh khi phù hợp.
- Ghi nhận quyền truy cập tạm cho đối tác theo nguyên tắc cần biết và thu hồi khi hết nhiệm vụ.
- Phân biệt **quyền được truy cập** với **quyền được giữ bản sao sau khi kết thúc hợp đồng**.

Điều này giúp quản lý tài sản bàn giao đồng thời bảo vệ khả năng phục hồi và khả năng truy vết của hệ thống ERP.

## 11. Gắn điều kiện bàn giao với từng mốc của dự án

Nếu chỉ yêu cầu bàn giao “cuối dự án”, khách hàng có thể nhận toàn bộ tài liệu quá muộn để kiểm tra, còn đối tác khó sửa vì nhân sự đã giải tán. Nên xác định các **mốc bàn giao tăng dần**:

| Mốc | Tài sản/bằng chứng phải có | Ai chủ trì xác nhận |
|---|---|---|
| **Ký hợp đồng/SOW** | Danh mục deliverable dự kiến, phân loại quyền, mẫu nghiệm thu, điều kiện cấp phép và phụ thuộc | Procurement/pháp chế, chủ dự án, IT |
| **Kết thúc khảo sát và fit-gap** | Quy trình AS-IS/TO-BE, bảng yêu cầu và gap, quyết định thiết kế, bản kế hoạch mã mở rộng | Chủ quy trình và quản lý dự án |
| **Kết thúc xây dựng/cấu hình** | Source/config đã định danh phiên bản, dependency, thiết kế tích hợp, tài liệu build và triển khai | Kiến trúc sư/IT, phụ trách tích hợp |
| **Trước SIT/UAT** | Kịch bản kiểm thử, phân quyền, dữ liệu mẫu, version hệ thống được thử | Key user, chủ quy trình, QA/IT |
| **Trước go-live/cutover** | Bộ bản phát hành, runbook, dữ liệu đối soát, kế hoạch rollback, đầu mối hỗ trợ, quyền vận hành | Ban điều hành cutover và các chủ nghiệp vụ |
| **Kết thúc hypercare** | Hồ sơ lỗi và cách xử lý, tài liệu “as-built” theo phiên bản chạy, tri thức hỗ trợ, quyền quản trị tiếp nhận | IT/vận hành và chủ quy trình |
| **Nghiệm thu cuối hoặc kết thúc hợp đồng** | Danh mục tài sản có chữ ký, giấy phép/điều khoản sử dụng, bản bàn giao cuối, kế hoạch hỗ trợ và chuyển giao | Đại diện khách hàng có thẩm quyền theo hợp đồng |

Nếu nghiệm thu kỹ thuật và nghiệp vụ diễn ra ở các mốc khác nhau, cần ghi **loại chấp nhận**: nhận đủ tài liệu, chấp nhận chức năng, sẵn sàng go-live, kết thúc hypercare hoặc nghiệm thu hợp đồng. Một chữ ký nhận file không đương nhiên thay cho UAT và không tự chấm dứt mọi nghĩa vụ bảo hành nếu hợp đồng quy định khác.

### 11.1. Tiêu chí nghiệm thu tài sản bàn giao

Có thể định nghĩa cho mỗi ID tài sản:

- **Đầy đủ:** đủ thành phần theo danh mục và phạm vi đã duyệt.
- **Truy cập được:** doanh nghiệp thực sự mở, tải, đọc hoặc thực thi được trong môi trường được phép.
- **Đúng phiên bản:** trùng release dự kiến và tương thích ERP, cấu hình, dữ liệu được nghiệm thu.
- **Đủ quyền:** có văn bản xác định quyền sử dụng, sửa, sao lưu và bên hỗ trợ được tiếp cận theo nhu cầu đã duyệt.
- **Có thể tái sử dụng/bảo trì:** tài liệu có nguồn chỉnh sửa, source có hướng dẫn build/deploy, phụ thuộc được khai báo.
- **Đã được kiểm tra:** có kết quả build/test/UAT/đối soát hoặc diễn tập vận hành tương ứng.
- **Có người nhận:** chủ nghiệp vụ, IT, dữ liệu hay vận hành ký đúng loại biên bản.
- **Có xử lý tồn đọng:** lỗi hoặc hạn chế còn lại có mức độ, tác động, người phụ trách, hạn giải quyết và quyết định chấp nhận/không chấp nhận.

Ngưỡng chấp nhận cần gắn với **rủi ro của tài sản**. Ví dụ, tài liệu mô tả quy trình cần kiểm tra tính đúng; connector chuyển dữ liệu cần kiểm thử sai lệch, xử lý lỗi và tính nhất quán; script cutover cần diễn tập trên môi trường đại diện.

## 12. Viết phạm vi quyền và bàn giao vào SOW như thế nào?

SOW nên gắn chặt với hợp đồng chính và phụ lục giấy phép. Khi có nhiều tài liệu pháp lý, cần thống nhất **thứ tự ưu tiên áp dụng** để tránh mâu thuẫn giữa một lời hứa trong SOW và giới hạn ở giấy phép ERP hoặc thư viện bên thứ ba.

### 12.1. Các mục nên có

1. **Định nghĩa và danh mục:** liệt kê deliverable, phiên bản, định dạng, nguồn gốc, người nhận và tiêu chí nghiệm thu.
2. **Phân loại quyền:** phần mềm lõi, tài sản có trước, phần viết riêng, mã bên thứ ba, tài liệu và dữ liệu; xác định quyền đối với từng nhóm.
3. **Phạm vi giấy phép/được chuyển giao:** các hành vi được phép, pháp nhân, người được ủy quyền, môi trường, thời hạn và các giới hạn.
4. **Nghĩa vụ bàn giao:** thời điểm, kho lưu trữ, bản nguồn chỉnh sửa, source nếu thuộc phạm vi, dependency, giấy phép, hướng dẫn build/deploy/test, thông số không chứa secret.
5. **Nghĩa vụ về thành phần thứ ba:** đối tác có quyền cung cấp và sử dụng hợp lệ, công bố điều kiện và phụ thuộc, kế hoạch xử lý khi thành phần không còn hỗ trợ.
6. **Điều kiện nghiệm thu và xử lý thiếu:** cách kiểm tra, thời hạn phản hồi, cách sửa và bàn giao lại; sự khác nhau giữa nhận file và chấp nhận chức năng.
7. **Hỗ trợ, bảo hành và duy trì quyền sử dụng:** SLA, thời gian sửa lỗi, cập nhật tài liệu, quyền khai thác sau khi kết thúc hợp đồng, chuyển giao cho nhà cung cấp mới.
8. **Bảo mật và dữ liệu:** truy cập tối thiểu, giới hạn xử lý, thu hồi quyền, quyền xuất/chuyển dữ liệu và nghĩa vụ sau khi kết thúc hợp đồng.
9. **Quản trị thay đổi:** nếu thêm module, connector, báo cáo hoặc thư viện, danh mục quyền và đầu ra phải cập nhật theo yêu cầu thay đổi đã duyệt.

### 12.2. Ví dụ nội dung mô tả yêu cầu hợp đồng

Các đoạn dưới đây là **mẫu diễn giải cho đội dự án thảo luận và pháp chế rà soát**, không phải điều khoản mặc định phù hợp với mọi hợp đồng hoặc hệ thống ERP.

> **Về danh mục:** Với mỗi đầu ra thuộc phạm vi, đối tác cập nhật danh mục bàn giao ghi rõ mã, chức năng, thành phần, định dạng, phiên bản, nguồn gốc, giấy phép/giới hạn, vị trí lưu và tiêu chí kiểm tra. Danh mục được hai bên xác nhận theo các mốc nghiệm thu.
>
> **Về phần tạo riêng:** Quyền sở hữu hoặc quyền khai thác đối với mã và tài liệu được phát triển riêng cho khách hàng được xác định tại phụ lục quyền. Trong giới hạn đối tác có quyền cấp, doanh nghiệp cần được phép vận hành, sao lưu, sửa đổi và giao cho nhà thầu được ủy quyền bảo trì các phần cần thiết để sử dụng giải pháp đã nghiệm thu, theo các điều kiện được thỏa thuận.
>
> **Về tài sản có trước/bên thứ ba:** Đối tác công bố thành phần có trước hoặc bên thứ ba được dùng trong giải pháp, giới hạn giấy phép và các điều kiện/chi phí cần thiết để doanh nghiệp tiếp tục sử dụng, bảo trì, nâng cấp và chuyển giao hỗ trợ.
>
> **Về kiểm tra bàn giao:** Đối với phần mã thuộc diện bàn giao source, bên nhận được phép kiểm tra khả năng đọc, dựng, kiểm thử và triển khai trong môi trường có giấy phép phù hợp. Tài sản chưa đáp ứng tiêu chí sẽ được ghi nhận, sửa và kiểm tra lại theo cơ chế đã thỏa thuận.

Cần kiểm tra điều khoản về **thời điểm quyền có hiệu lực** (ví dụ gắn với việc thanh toán hoặc nghiệm thu được thỏa thuận), quyền còn lại sau kết thúc hợp đồng, và các giới hạn thương mại khác. Không nên viết quyền rộng hơn phạm vi đối tác có thể cấp theo giấy phép bên thứ ba.

## 13. Tình huống xuyên suốt: chuyển giao cho đối tác bảo trì mới

**Tình huống giả định:** Công ty Minh An triển khai ERP cho mua hàng, kho và kế toán. Đối tác A xây một connector nhận hóa đơn điện tử, tùy biến luồng duyệt mua hàng và cung cấp bảng đối soát dữ liệu. Sau 12 tháng, doanh nghiệp dự kiến mời đối tác B bảo trì và mở thêm hai kho.

Khi rà soát, phát hiện:

| Tài sản | Hiện trạng | Rủi ro |
|---|---|---|
| Connector hóa đơn | Có file cài, source nằm trong repository tài khoản cá nhân kỹ sư đối tác A | Không thể tự sửa và kiểm soát phát hành nếu kỹ sư nghỉ việc |
| Workflow phê duyệt | Có trên production, thiếu bản xuất cấu hình và ma trận vai trò cập nhật | Dễ mất cấu hình khi chuyển môi trường; kiểm thử phân quyền khó khăn |
| Tài liệu giải pháp | Có bản PDF cũ, chưa ghi thay đổi sau UAT | Đối tác B có thể sửa sai chức năng hoặc xử lý ngoại lệ sai |
| Thư viện tích hợp | Dùng SDK thương mại do A cấp phép, không rõ B có được sử dụng hay không | Việc bảo trì có thể vi phạm giấy phép hoặc gián đoạn sau khi A rời |
| Chuyển dữ liệu | Chỉ còn tổng số dư đã nhập, thiếu mapping và biên bản đối soát | Khó kiểm tra sai lệch khi mở kho mới hoặc phục hồi dữ liệu |
| Tài khoản API | Khóa API do A quản lý, không rõ quy trình thu hồi và cấp lại | Rủi ro vận hành và truy cập kéo dài không kiểm soát |

### 13.1. Xử lý trước khi cho B tiếp nhận

1. **Đóng băng danh mục ở phiên bản production:** nhận danh sách tất cả đầu ra, bản phát hành, tài liệu và dependency thực tế đang chạy.
2. **Đối chiếu quyền:** rà hợp đồng, phụ lục license, quyền đối với mã tùy biến và tài liệu; xác định B được quyền tiếp cận/sửa những gì, phần nào cần xin quyền bổ sung.
3. **Bàn giao năng lực kỹ thuật:** nhận repository theo phạm vi được phép, tài liệu build/deploy, dependency và tập cấu hình; để IT hoặc B thử dựng và kiểm tra trên môi trường kiểm thử hợp lệ.
4. **Bổ sung tài liệu “as-built”:** cập nhật workflow, ma trận quyền, API, mapping dữ liệu, lỗi đã biết, quy trình khôi phục và những thay đổi sau UAT.
5. **Chuyển quyền quản trị:** xác lập tài khoản tổ chức doanh nghiệp, cấp quyền cho B đúng nhiệm vụ, xoay vòng bí mật và thu hồi quyền không còn cần thiết của A theo kế hoạch.
6. **Nghiệm thu vận hành:** B cùng IT/chủ nghiệp vụ chạy thử luồng mua hàng → nhận kho → hóa đơn, lỗi mạng, gửi lại, số dư và những quyền kiểm soát quan trọng.
7. **Chốt trách nhiệm chuyển tiếp:** thống nhất thời điểm A hết nghĩa vụ, ai xử lý sự cố giữa hai bên và cách xử lý lỗi tồn đọng phát hiện sau bàn giao.

Nếu SDK của A không thể cấp lại cho B, **không tự ý sao chép**; nhóm dự án cần mua license mới, thương lượng điều chỉnh quyền hoặc thay dependency bằng giải pháp hợp lệ trước khi giao B sử dụng.

### 13.2. Tại sao biên bản nhận tài sản không đủ?

Giả sử ngày bàn giao có đủ 20 file nhưng không có quyền sửa, không thể dựng connector và không ai kiểm thử quy trình phê duyệt. Dự án **đã nhận file**, nhưng chưa đạt năng lực chuyển giao hỗ trợ. Một biên bản đạt yêu cầu nên chỉ ra **bằng chứng sử dụng được và quyền áp dụng**, đồng thời nêu rõ phần chưa đạt, cách xử lý, người chịu trách nhiệm và hạn chót.

## 14. Bài tập thực hành: phân loại và quyết định nghiệm thu

### Đề bài

Dự án ERP giả định vừa hoàn tất UAT và chuẩn bị nghiệm thu bàn giao đối tác. Bảng kiểm tra có năm mục:

| Mục | Kết quả nhận được |
|---|---|
| A | Bản PDF hướng dẫn xử lý giao dịch lỗi; doanh nghiệp cần chỉnh sửa để đưa vào cổng đào tạo nội bộ nhưng chưa rõ quyền sửa và bản nguồn. |
| B | Mã nguồn extension phê duyệt mua hàng; có repository và tag nhưng thiếu danh sách thư viện, hướng dẫn build. |
| C | Connector giao nhận dùng một SDK trả phí; đối tác nói khách hàng được dùng “miễn phí mãi mãi”, nhưng chưa xuất trình điều khoản của chủ SDK. |
| D | Tệp xuất dữ liệu kho gồm mã hàng, số lượng và tổng giá trị; thiếu mã kho, trạng thái và quan hệ chứng từ cần cho đối soát. |
| E | Ma trận phân quyền và bộ kịch bản UAT đã cập nhật; IT và chủ quy trình đã kiểm thử trên phiên bản chuẩn bị go-live, lưu được bằng chứng và xác nhận quyền dùng tài liệu cho bảo trì nội bộ. |

**Yêu cầu:** với từng mục, hãy xác định có thể nghiệm thu **tài sản đó** ngay hay cần điều kiện bổ sung. Không đánh đồng nghiệm thu tài sản với nghiệm thu toàn bộ giải pháp ERP.

### Tự đối chiếu

| Mục | Quyết định có thể đề xuất | Điều kiện/việc cần làm |
|---|---|---|
| **A** | **Chưa đủ điều kiện** đối với mục đích đào tạo cần sửa tài liệu. | Làm rõ quyền sao chép/sửa/chia sẻ nội bộ và bàn giao bản gốc chỉnh sửa được nếu có trong phạm vi đã thỏa thuận. |
| **B** | **Chưa đủ điều kiện** nếu tiêu chí là tiếp nhận được mã để bảo trì. | Cung cấp dependency và license, hướng dẫn build/test/deploy; đội nhận phải kiểm tra khả năng dựng trên môi trường hợp lệ. |
| **C** | **Chưa đủ bằng chứng về quyền**. | Đối chiếu giấy phép thực tế của chủ SDK, điều kiện gia hạn, quyền sử dụng khi thay đối tác, phí phát sinh và phương án xử lý. |
| **D** | **Chưa đủ điều kiện** cho nghiệm thu khả năng di chuyển/đối soát dữ liệu kho. | Bổ sung chiều dữ liệu và quan hệ chứng từ cần thiết; đối soát theo mã, kho, trạng thái và số lượng/giá trị. |
| **E** | **Có thể nghiệm thu riêng hạng mục** khi đáp ứng các tiêu chí trong SOW. | Ghi mã tài sản, phiên bản, vị trí lưu, người ký và trạng thái quyền; kiểm tra tài liệu khớp release bàn giao. |

Ở cả năm trường hợp, quyết định chính thức còn phụ thuộc **tiêu chí SOW và giấy phép được các bên thống nhất**. Không nên tự bổ sung yêu cầu nghiệm thu ngoài hợp đồng rồi coi đó là nghĩa vụ đã cam kết của đối tác; nếu phát hiện thiếu yêu cầu cần thiết, phải xử lý bằng cơ chế thay đổi, bổ sung thỏa thuận hoặc quyết định chấp nhận rủi ro thích hợp.

## 15. Danh sách kiểm tra trước khi ký nghiệm thu bàn giao

Có thể dùng các câu hỏi sau trong cuộc họp với đối tác:

1. **Danh mục có đủ không?** Từng đầu ra có mã, tên, phiên bản, vị trí lưu, nguồn gốc, người nhận và tiêu chí nghiệm thu?
2. **Quyền đã rõ chưa?** Phần lõi, mã mở rộng, công cụ có trước, thư viện bên thứ ba, tài liệu và dữ liệu đã được phân loại; phạm vi giấy phép/chuyển giao có bằng chứng?
3. **Có thể sử dụng tiếp không?** Doanh nghiệp và nhà thầu được ủy quyền có quyền phù hợp để chạy, sao lưu, cập nhật, bảo trì, mở chi nhánh và tiếp tục dùng sau khi hợp đồng dịch vụ kết thúc?
4. **Source và cấu hình có thể tiếp nhận không?** Các hạng mục yêu cầu bàn giao mã đã có tag, dependency, build/test/deploy, tài liệu hỗ trợ và biên bản thử tiếp nhận?
5. **Dữ liệu có sử dụng được không?** Dữ liệu chủ, chứng từ mở, lịch sử thuộc phạm vi, quan hệ và tệp đính kèm có thể xuất và đối soát?
6. **Tài liệu có đúng phiên bản không?** Có bản sửa được khi cần, bản duyệt, lịch sử thay đổi và hướng dẫn khớp hệ thống go-live?
7. **Hạ tầng và quyền quản trị đã chuyển chưa?** Có tài khoản doanh nghiệp, quyền truy cập hợp lệ, backup, giám sát, bí mật quản lý an toàn và kế hoạch thu hồi quyền cũ?
8. **Giấy phép và phụ thuộc đã liệt kê chưa?** Thư viện bên thứ ba, SDK, add-on và các phí/giới hạn còn hiệu lực khi mở rộng hoặc thay đối tác?
9. **Bằng chứng đã đủ chưa?** Đã thử dựng mã, chạy tích hợp, kiểm tra phân quyền, đối soát dữ liệu và diễn tập vận hành theo điều kiện đã thống nhất?
10. **Phần còn tồn đã được quyết định chưa?** Từng lỗi/thiếu có mức độ, tác động, người xử lý, hạn sửa và chủ thể có quyền chấp nhận?
11. **Chuyển hỗ trợ đã rõ chưa?** Ai tiếp nhận lỗi sau go-live, thời điểm kết thúc hypercare, SLA và cơ chế chuyển giao đối tác mới?
12. **Pháp lý và hợp đồng nhất quán chưa?** SOW, giấy phép sản phẩm, phụ lục quyền, điều khoản bảo mật và điều khoản chấm dứt có mâu thuẫn nào cần giải quyết?

## Ghi nhớ

- **Nhận tài sản, có quyền sử dụng và có khả năng bảo trì là ba điều khác nhau.**
- Hãy **phân loại quyền theo nguồn gốc**: sản phẩm ERP lõi, tài sản có trước của đối tác, phần phát triển riêng, thành phần bên thứ ba, tài liệu và dữ liệu doanh nghiệp.
- Phạm vi quyền cần phục vụ **vận hành, sao lưu, bảo trì, nâng cấp, mở rộng, kiểm thử và chuyển giao nhà thầu được ủy quyền**, trong giới hạn giấy phép và thỏa thuận hợp pháp.
- Mỗi sản phẩm bàn giao phải có **định danh, phiên bản, vị trí lưu, quyền áp dụng, điều kiện nghiệm thu và người nhận**.
- Bàn giao mã mở rộng cần quan tâm **source, dependency, giấy phép, khả năng build/deploy và quyền sửa**, còn bàn giao dữ liệu cần quan tâm **độ đầy đủ và khả năng đối soát**.
- Quyền và hồ sơ bàn giao phải được quản trị **từ lúc ký SOW đến hết hypercare**, giúp doanh nghiệp tiếp tục vận hành ERP khi thay đổi nhân sự, đối tác hoặc lộ trình triển khai.
