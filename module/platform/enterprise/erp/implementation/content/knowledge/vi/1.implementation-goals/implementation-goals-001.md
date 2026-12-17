# Phân biệt triển khai ERP với cài đặt phần mềm hoặc thay hệ thống kế toán

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích sự khác nhau giữa **cài đặt phần mềm**, **thay hệ thống kế toán** và **triển khai ERP (Enterprise Resource Planning – hoạch định nguồn lực doanh nghiệp)**.
- Nhận ra vì sao một dự án ERP phải giải quyết **quy trình liên phòng ban, dữ liệu, kiểm soát, con người và vận hành**, bên cạnh cấu hình hệ thống.
- Xác định phạm vi, kết quả bàn giao và tiêu chí nghiệm thu phù hợp trước khi gọi một dự án là “triển khai ERP”.
- Phân biệt việc đưa hệ thống vào sử dụng với việc chứng minh hệ thống hỗ trợ được nghiệp vụ thực tế.

Bài học nằm trong chủ đề **Mục tiêu triển khai** của hoạt động **ERP_IMPLEMENTATION**: lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Ba khái niệm khác nhau ở đâu?

### 1.1. Cài đặt phần mềm: làm cho công cụ có thể chạy

**Cài đặt phần mềm** là tập hợp công việc kỹ thuật để ứng dụng sẵn sàng sử dụng: tạo môi trường, cài đặt hoặc cấp tài khoản dịch vụ, cấu hình kết nối cơ bản, thiết lập người dùng, kiểm tra đăng nhập và xác nhận ứng dụng hoạt động.

Ví dụ: đội IT triển khai máy chủ, tạo cơ sở dữ liệu, cài một ứng dụng ERP, cấu hình kết nối và chứng minh nhân viên đăng nhập được. Đây là **kết quả kỹ thuật cần thiết** trong nhiều dự án, nhưng chưa đủ để kết luận hệ thống đã đáp ứng nhu cầu kinh doanh.

Một phần mềm có thể chạy ổn định trong khi doanh nghiệp vẫn chưa trả lời được:

- Đơn hàng do ai phê duyệt, khi nào được giao và khi nào được ghi nhận doanh thu?
- Một mặt hàng dùng mã nào thống nhất giữa bán hàng, kho, mua hàng và kế toán?
- Quyền tạo nhà cung cấp có nên đồng thời cho phép duyệt thanh toán?
- Đơn hàng đang xử lý dở, số dư công nợ và tồn kho chuyển từ hệ thống cũ sang được kiểm chứng thế nào?
- Nếu tích hợp với hệ thống vận chuyển bị lỗi thì ai xử lý và xử lý theo quy trình nào?

**Đầu ra điển hình:** môi trường hoạt động, thông số kỹ thuật, quyền truy cập ban đầu, biên bản kiểm tra cài đặt. **Thước đo chính:** ứng dụng chạy, kết nối và chức năng kỹ thuật cơ bản hoạt động.

### 1.2. Thay hệ thống kế toán: thay công cụ ghi nhận và báo cáo tài chính

**Thay hệ thống kế toán** tập trung vào chuyển các nghiệp vụ và dữ liệu kế toán từ phần mềm cũ sang phần mềm mới: hệ thống tài khoản, chứng từ, sổ cái, phải thu, phải trả, tài sản, báo cáo tài chính, dữ liệu mở đầu kỳ và các quy tắc hạch toán liên quan.

Ví dụ: doanh nghiệp đổi phần mềm kế toán để cải thiện tốc độ khóa sổ và khả năng lập báo cáo; kế toán chuyển số dư và lịch sử chứng từ cần thiết sang hệ thống mới, kiểm tra các báo cáo và đào tạo nhân sự kế toán. Dự án này có thể thành công mà không thay đổi cách bộ phận bán hàng tiếp nhận đơn, kho soạn hàng hay mua hàng duyệt yêu cầu mua.

Thay hệ thống kế toán **có thể là một phần của dự án ERP**, nhưng không mặc nhiên là triển khai ERP toàn diện. Nếu dự án chỉ thay nơi nhập bút toán mà các bộ phận khác tiếp tục làm việc rời rạc, các điểm nghẽn liên phòng ban vẫn tồn tại.

**Đầu ra điển hình:** cấu hình nghiệp vụ kế toán, dữ liệu kế toán chuyển đổi và đối soát, báo cáo đúng yêu cầu, người dùng kế toán sử dụng thành thạo. **Thước đo chính:** giao dịch kế toán ghi nhận chính xác, số dư và báo cáo đối chiếu được, khóa sổ vận hành ổn định.

### 1.3. Triển khai ERP: đưa mô hình vận hành liên phòng ban vào hệ thống

**Triển khai ERP** là dự án tổ chức và công nghệ nhằm vận hành các quy trình doanh nghiệp đã xác định trên một nền tảng ERP cùng những hệ thống tích hợp liên quan. Công việc thường bao gồm lựa chọn giải pháp, xác định phạm vi, khảo sát hiện trạng, thiết kế quy trình đích, phân tích phù hợp/chênh lệch (*fit-gap*), cấu hình, tích hợp, phân quyền, chuẩn hóa và chuyển dữ liệu, kiểm thử, đào tạo, chuyển đổi vận hành, nghiệm thu và hỗ trợ sau triển khai.

Trọng tâm là một giao dịch phải đi đúng **luồng nghiệp vụ từ đầu đến cuối**, có dữ liệu nhất quán, trách nhiệm rõ và kiểm soát phù hợp. Chẳng hạn, một đơn bán hàng có thể ảnh hưởng đến kiểm tra tồn khả dụng, giao hàng, hóa đơn, công nợ và báo cáo quản trị. Các bộ phận cần nhìn nhận cùng một thực thể nghiệp vụ qua các bước xử lý.

ERP có thể triển khai theo nhiều giai đoạn: doanh nghiệp bắt đầu bằng tài chính và mua hàng, rồi bổ sung kho, bán hàng hoặc sản xuất. **Không bắt buộc bật tất cả phân hệ cùng lúc** mới được coi là triển khai ERP; điều quan trọng là có mục tiêu kinh doanh, thiết kế quy trình và dữ liệu, lộ trình tích hợp, quyền sở hữu nghiệp vụ và tiêu chí chấp nhận phù hợp với phạm vi từng giai đoạn.

**Đầu ra điển hình:** quy trình liên phòng ban vận hành được, dữ liệu và quyền nhất quán, các tích hợp cần thiết đã kiểm thử, người dùng thực hiện được công việc, hệ thống được chuyển giao và hỗ trợ ổn định. **Thước đo chính:** quy trình kinh doanh đạt kết quả đã cam kết, không chỉ phần mềm chạy được.

> **Điểm phân biệt cốt lõi:** Cài đặt trả lời “**phần mềm có chạy không?**”; thay hệ thống kế toán trả lời “**nghiệp vụ và số liệu kế toán có chuyển sang công cụ mới đúng không?**”; triển khai ERP trả lời “**doanh nghiệp có vận hành được các quy trình trong phạm vi dự án, với dữ liệu và kiểm soát xuyên bộ phận, trên giải pháp mới không?**”.

## 2. So sánh theo các chiều quản trị dự án

| Chiều so sánh | Cài đặt phần mềm | Thay hệ thống kế toán | Triển khai ERP |
|---|---|---|---|
| Mục tiêu trực tiếp | Ứng dụng sẵn sàng về kỹ thuật | Chuyển và cải thiện nghiệp vụ kế toán | Thực thi quy trình và quản trị nguồn lực theo phạm vi liên chức năng |
| Phạm vi chính | Hạ tầng, môi trường, kết nối, tài khoản | Hạch toán, chứng từ, sổ sách, báo cáo | Quy trình, ứng dụng, dữ liệu, quyền, tích hợp, con người |
| Người chịu trách nhiệm kết quả | Chủ yếu IT/vận hành kỹ thuật | Kế toán, tài chính và IT | Ban bảo trợ, chủ quy trình các bộ phận, quản lý dự án, IT và đối tác |
| Dữ liệu quan tâm | Dữ liệu cấu hình, kiểm tra kết nối | Danh mục và số dư/chứng từ kế toán | Dữ liệu chủ, giao dịch mở, lịch sử cần dùng và quy tắc nhất quán giữa các bộ phận |
| Kiểm thử tiêu biểu | Cài đặt, đăng nhập, kết nối, sao lưu | Chứng từ, báo cáo, đối soát, khóa sổ | Kiểm thử tích hợp, tình huống đầu-cuối, phân quyền, ngoại lệ, UAT theo vai trò |
| Thay đổi cách làm việc | Có thể rất ít | Chủ yếu tại bộ phận tài chính/kế toán | Có thể thay đổi nhiều vai trò, điểm bàn giao, quy tắc duyệt và cách phối hợp |
| Tiêu chí hoàn tất | Môi trường hoạt động theo cấu hình | Số liệu kế toán đúng và công việc kế toán chạy được | Quy trình trọng yếu vận hành và được chủ nghiệp vụ nghiệm thu |
| Rủi ro bỏ sót | Ứng dụng chạy nhưng chưa dùng được cho công việc | Báo cáo đúng nhưng dữ liệu nguồn tiếp tục rời rạc | Kháng cự thay đổi, lệch quy trình, tích hợp và dữ liệu sai, gián đoạn vận hành |

Ba phạm vi này **có thể nằm trong cùng một dự án**: cài đặt là một hạng mục kỹ thuật; chuyển đổi kế toán là một hoặc nhiều hạng mục nghiệp vụ; triển khai ERP là chương trình phối hợp các hạng mục để đạt mục tiêu vận hành. Tên sản phẩm hay hợp đồng do nhà cung cấp đặt không tự xác định được phạm vi thực tế.

## 3. Ví dụ: một đơn hàng làm lộ sự khác biệt

**Tình huống minh họa (giả định):** Công ty phân phối Sao Bắc có bộ phận bán hàng, mua hàng, kho và kế toán. Khách đặt **10 bộ sản phẩm**, đơn giá **1.000.000 đồng/bộ** (chưa xét thuế và chiết khấu). Kho hiện có **7 bộ**; cần bổ sung **3 bộ** trước khi giao đủ. Doanh nghiệp đang nhập đơn vào bảng tính, kiểm tra tồn qua điện thoại và chuyển chứng từ cho kế toán sau khi giao hàng.

### Nếu chỉ cài đặt phần mềm

IT thiết lập môi trường mới và tạo tài khoản. Nhân viên truy cập được ứng dụng. Tuy nhiên, nếu chưa thống nhất mã hàng, cách kiểm tra tồn, quy trình mua bổ sung và chứng từ bàn giao, đơn hàng 10 bộ vẫn phải xử lý bằng bảng tính, điện thoại và nhập lại dữ liệu. **Đăng nhập thành công không chứng minh đơn hàng được xử lý thành công.**

### Nếu chỉ thay phần mềm kế toán

Kế toán có thể ghi nhận hóa đơn **10.000.000 đồng** (trong giả định không xét thuế/chiết khấu) và công nợ bằng ứng dụng mới sau khi nhận thông tin. Nhưng bán hàng có thể vẫn không biết kho còn 7 bộ; mua hàng vẫn chưa nhận tín hiệu yêu cầu mua 3 bộ; thông tin giao hàng tiếp tục phải tổng hợp thủ công. **Số liệu kế toán được chuyển đổi, còn nút thắt đầu-cuối chưa chắc được giải quyết.**

### Nếu triển khai ERP theo luồng bán hàng đến thu tiền

Dự án xác định người chịu trách nhiệm và quy tắc tại từng bước: tạo đơn, kiểm tra tồn/điều kiện bán, đề nghị mua bổ sung, nhận hàng, xuất kho, phát hành hóa đơn, theo dõi công nợ và phân tích kết quả. Những bước này có thể nằm trên ERP hoặc qua các hệ thống tích hợp đã được kiểm soát.

```mermaid
flowchart LR
    A["Bán hàng\nTạo đơn 10 bộ"] --> B["Kiểm tra tồn\nKhả dụng 7 bộ"]
    B --> C["Mua hàng\nBổ sung 3 bộ"]
    C --> D["Kho\nNhận, chuẩn bị và giao 10 bộ"]
    D --> E["Kế toán\nHóa đơn và công nợ"]
    E --> F["Quản trị\nTheo dõi đơn, tồn và kết quả"]
```

Để minh họa được xem là **triển khai thành công**, đội dự án còn cần chứng minh:

1. **Quy trình:** ai được tạo/duyệt đơn, xử lý thiếu hàng, giao thiếu, hủy đơn, trả hàng; có quy tắc và người xử lý ngoại lệ.
2. **Dữ liệu:** mã hàng và khách hàng được ánh xạ đúng; tồn đầu kỳ, đơn mở và công nợ nếu được chuyển đều có kết quả đối chiếu.
3. **Phân quyền:** bán hàng không tự sửa số dư kế toán; quyền phê duyệt và thực hiện các giao dịch nhạy cảm được phân tách phù hợp.
4. **Tích hợp:** khi hệ thống bán hàng, kho, kế toán hoặc đối tác giao vận tách rời, giao dịch được truyền đầy đủ; có cách nhận biết và xử lý lỗi, tránh ghi nhận trùng.
5. **Kiểm thử:** người dùng của **nhiều bộ phận** chạy thử đơn từ lúc tạo đến khi phát sinh công nợ, đồng thời kiểm tra các tình huống thiếu hàng và trả hàng.
6. **Vận hành:** người dùng được đào tạo; có kế hoạch chuyển đổi (*cutover*), xử lý sự cố và hỗ trợ sau khi đưa vào hoạt động.

Nếu chỉ chạy được “đường đi thuận lợi” mà không xử lý sai lệch dữ liệu, giao dịch lỗi hoặc người dùng thiếu quyền, dự án vẫn mang rủi ro đáng kể khi go-live.

## 4. Vì sao triển khai ERP không thể chỉ giao cho IT hoặc kế toán?

ERP gắn quyết định kỹ thuật với trách nhiệm vận hành. IT biết cấu hình và tích hợp; người làm nghiệp vụ mới xác nhận quy trình có đáp ứng cách doanh nghiệp làm việc và yêu cầu kiểm soát hay không.

| Vai trò | Trách nhiệm đối với kết quả triển khai |
|---|---|
| **Nhà bảo trợ (sponsor)** | Phê duyệt mục tiêu, phạm vi, ngân sách, ưu tiên và xử lý xung đột liên phòng ban. |
| **Chủ quy trình (process owner)** | Quyết định quy tắc nghiệp vụ, thiết kế quy trình đích, chấp nhận rủi ro còn lại và ký nghiệm thu nghiệp vụ. |
| **Quản lý dự án ERP** | Điều phối tiến độ, phụ thuộc, thay đổi phạm vi, rủi ro và tiêu chí chuyển giai đoạn. |
| **IT/kiến trúc và bảo mật** | Chịu trách nhiệm môi trường, tích hợp, định danh, phân quyền, an toàn và vận hành kỹ thuật. |
| **Chủ dữ liệu và người dùng chủ chốt** | Làm sạch, đối soát dữ liệu; viết/chạy kịch bản UAT, hướng dẫn người dùng. |
| **Đối tác triển khai** | Tư vấn giải pháp, cấu hình, hỗ trợ chuyển đổi và bàn giao theo phạm vi cam kết. |

Một dự án có thể có ít người kiêm nhiều vai trò, nhưng **quyền quyết định** cần được xác định. Nhà cung cấp không nên tự quyết quy tắc ghi nhận doanh thu của doanh nghiệp; IT không thể tự xác nhận luồng giao hàng đúng; kế toán không thể thay chủ kho nghiệm thu kiểm đếm và xuất hàng.

## 5. Những việc phải có trong kế hoạch triển khai ERP

Không phải mọi dự án đều theo một lịch trình tuyến tính, nhưng mỗi nhóm công việc dưới đây cần có đầu ra và người chấp nhận rõ ràng.

| Nhóm công việc | Câu hỏi phải trả lời | Đầu ra có thể kiểm chứng |
|---|---|---|
| **1. Xác định mục tiêu và phạm vi** | Vấn đề nào cần giải quyết? Quy trình, công ty, chi nhánh, phân hệ nào nằm trong giai đoạn này? | Mục tiêu đo được, phạm vi/ngoài phạm vi, chủ quy trình, tiêu chí thành công. |
| **2. Khảo sát AS-IS và thiết kế TO-BE** | Hiện nay giao dịch đi qua các bước nào? Điểm nghẽn và điểm kiểm soát nằm ở đâu? | Sơ đồ quy trình hiện tại/đích, yêu cầu nghiệp vụ, danh sách khác biệt *fit-gap*. |
| **3. Lựa chọn giải pháp và thiết kế xử lý chênh lệch** | Dùng tính năng chuẩn, thay quy trình, cấu hình hay tùy biến? Ai phê duyệt quyết định? | Phương án xử lý từng gap, kiến trúc giải pháp, quyết định được phê duyệt. |
| **4. Cấu hình, tích hợp, phân quyền** | Các bộ phận chia sẻ dữ liệu và kiểm soát thao tác thế nào? | Quy trình đã cấu hình, đặc tả/tích hợp hoạt động, ma trận vai trò–quyền. |
| **5. Di chuyển và đối soát dữ liệu** | Dữ liệu nào chuyển, ai làm sạch, đối soát theo quy tắc nào? | Ánh xạ dữ liệu, nhật ký chuyển đổi, kết quả đối soát và xử lý sai lệch. |
| **6. Kiểm thử và đào tạo** | Kịch bản nghiệp vụ thực tế, ngoại lệ và liên phòng ban có chạy được không? | Kết quả kiểm thử tích hợp/SIT, UAT có chữ ký, lỗi được xử lý, hồ sơ đào tạo. |
| **7. Chuyển đổi và nghiệm thu** | Khi nào ngừng nhập hệ thống cũ, dữ liệu chốt lúc nào, có phương án quay lui không? | Kế hoạch cutover, điều kiện go/no-go, biên bản nghiệm thu, phương án dự phòng. |
| **8. Hỗ trợ vận hành** | Khi lỗi dữ liệu hoặc quy trình xảy ra sau go-live, ai tiếp nhận và xử lý? | Kênh hỗ trợ, đầu mối xử lý, thời gian phản hồi, theo dõi tồn đọng, bàn giao vận hành. |

### 5.1. Fit-gap: không đồng nhất “đã có chức năng” với “đã đáp ứng quy trình”

*Fit-gap* so sánh yêu cầu nghiệp vụ với khả năng chuẩn của giải pháp:

- **Fit:** chức năng chuẩn và cách tổ chức vận hành đáp ứng yêu cầu; có thể cấu hình, đào tạo và sử dụng.
- **Gap:** tồn tại khác biệt cần được giải quyết bằng thay đổi quy trình, cấu hình, tích hợp, mở rộng hoặc tùy biến có kiểm soát.

Ví dụ, doanh nghiệp yêu cầu kiểm tra hạn mức công nợ trước khi duyệt đơn. Không thể chỉ kiểm tra “có màn hình đơn hàng”; phải xác định **thời điểm kiểm tra, dữ liệu công nợ lấy từ đâu, ai được vượt hạn mức và ngoại lệ được lưu vết ra sao**.

Tùy biến phần mềm chỉ là một phương án. Mỗi tùy biến tăng chi phí thử nghiệm, bảo trì và nâng cấp; quyết định cần dựa trên lợi ích nghiệp vụ, rủi ro và khả năng dùng chuẩn.

### 5.2. Dữ liệu: nhập được chưa chắc đã đúng

Trong thay kế toán, đối soát có thể tập trung vào số dư tài khoản và chứng từ. Trong ERP, phạm vi dữ liệu cần xét thêm danh mục khách hàng/nhà cung cấp/mặt hàng, đơn mua/bán còn mở, tồn theo kho, lô hoặc đơn vị tính (nếu dùng), và các tham chiếu giữa chúng.

Đối soát nên có **nhiều chiều**: số lượng bản ghi, tổng giá trị, khóa và quan hệ giữa bản ghi, trạng thái chứng từ và các trường hợp ngoại lệ. Chẳng hạn, tổng tồn kho bằng nhau vẫn chưa đủ nếu tồn bị gán nhầm kho hoặc mã hàng. Sai lệch phải có chủ sở hữu, mức độ ảnh hưởng và cách xử lý được phê duyệt trước khi chuyển đổi.

### 5.3. Phân quyền và kiểm thử: đúng chức năng nhưng sai người vẫn là lỗi

Cấu hình phân quyền chỉ theo “ai thấy màn hình nào” có thể bỏ sót xung đột trách nhiệm. Ví dụ, quyền tạo nhà cung cấp và quyền phê duyệt thanh toán cùng nằm trong một vai trò sẽ tạo rủi ro kiểm soát. Dự án phải kiểm tra chức năng **theo vai trò, theo điểm phê duyệt và theo giao dịch xuyên bộ phận**, kể cả quyền bị từ chối đúng cách.

Có thể phân biệt:

- **Kiểm thử kỹ thuật/đơn chức năng:** một trường nhập, một báo cáo hoặc một API hoạt động.
- **Kiểm thử tích hợp (SIT):** dữ liệu và trạng thái được truyền đúng giữa các phân hệ/hệ thống, gồm cả xử lý lỗi.
- **Kiểm thử chấp nhận của người dùng (UAT):** chủ quy trình và người dùng thực tế xác nhận kịch bản công việc, kết quả và ngoại lệ đáp ứng yêu cầu.

Chỉ kế toán ký UAT cho luồng bán–kho–mua–kế toán là chưa đủ nếu công việc của kho hoặc mua hàng nằm trong phạm vi triển khai.

## 6. Định nghĩa “hoàn thành” và “thành công” bằng bằng chứng

Cần phân biệt ba mốc:

1. **Cài đặt xong:** môi trường hoạt động và kiểm tra kỹ thuật đạt.
2. **Sẵn sàng go-live:** dữ liệu được đối soát, quy trình trọng yếu đã được chấp nhận, người dùng và hỗ trợ sẵn sàng, có quyết định go/no-go.
3. **Triển khai thành công:** hệ thống vận hành thực tế ổn định trong khoảng thời gian theo kế hoạch, các bộ phận hoàn thành công việc và chỉ số mục tiêu được theo dõi.

Một bộ **tiêu chí nghiệm thu minh họa** có thể bao gồm:

| Loại bằng chứng | Ví dụ tiêu chí (phải điều chỉnh theo dự án) |
|---|---|
| Quy trình | Các kịch bản quan trọng từ đầu đến cuối có kết quả UAT đạt và được chủ quy trình xác nhận. |
| Dữ liệu | Các số dư/chứng từ và dữ liệu chủ thuộc phạm vi chuyển đổi được đối soát theo ngưỡng đã phê duyệt; mọi sai lệch tồn đọng có người chịu trách nhiệm và quyết định xử lý. |
| Tích hợp | Các luồng trao đổi dữ liệu thiết yếu xử lý được giao dịch đúng, giao dịch lỗi, gửi lại và ngăn trùng lặp theo thiết kế. |
| Quyền và kiểm soát | Vai trò nghiệp vụ và các cặp quyền xung đột trọng yếu được kiểm tra và chấp thuận. |
| Sẵn sàng vận hành | Người dùng chính được đào tạo, tài liệu và đầu mối hỗ trợ có sẵn; cutover và phương án quay lui đã được diễn tập hoặc xem xét phù hợp mức rủi ro. |
| Kết quả kinh doanh | Ví dụ giảm nhập liệu lặp, rút ngắn thời gian xử lý đơn/khóa sổ, tăng khả năng truy vết; có số đo trước–sau. |

Các tiêu chí nêu trên là **minh họa**, không phải ngưỡng cố định áp dụng cho mọi doanh nghiệp. Một dự án nên thống nhất cách đo, dữ liệu gốc, thời điểm đo và người xác nhận ngay từ khi lập kế hoạch.

Ví dụ, tuyên bố “tự động hóa quy trình mua hàng” chưa đủ cụ thể. Mục tiêu có thể viết thành “giảm tỷ lệ yêu cầu mua phải nhập lại thủ công từ mức nền do doanh nghiệp đo được xuống mức đích đã được phê duyệt trong ba kỳ theo dõi sau go-live”. Nếu không có số đo ban đầu, rất khó xác nhận lợi ích thực tế.

## 7. Nhận diện phạm vi dự án qua bốn tình huống

| Tình huống | Cách gọi chính xác hơn | Lý do |
|---|---|---|
| A. IT tạo môi trường ERP, cài đặt, tích hợp đăng nhập một lần và bàn giao tài khoản; chưa xác định quy trình nghiệp vụ. | **Cài đặt/thiết lập kỹ thuật** | Đã chứng minh hệ thống có thể truy cập, chưa chứng minh quy trình vận hành. |
| B. Kế toán chuyển hệ thống tài khoản, chứng từ, số dư và báo cáo sang ứng dụng mới; bán hàng/kho vẫn làm quy trình cũ. | **Thay hệ thống kế toán** | Mục tiêu và nghiệm thu chủ yếu thuộc kế toán. |
| C. Doanh nghiệp thiết kế lại việc tiếp nhận đơn, bổ sung hàng, xuất kho, lập hóa đơn; quản lý mã dữ liệu, vai trò, tích hợp, UAT liên phòng ban và cutover. | **Triển khai ERP trong phạm vi được xác định** | Có tổ chức, dữ liệu, quy trình, kiểm soát và xác nhận kết quả đầu-cuối. |
| D. Giai đoạn 1 triển khai tài chính và mua hàng trên ERP; đã xác định chủ quy trình, tích hợp cần thiết, chuyển dữ liệu, UAT và lộ trình bổ sung kho. | **Một giai đoạn triển khai ERP** | Phạm vi theo giai đoạn vẫn là ERP nếu mục tiêu và trách nhiệm đầu-cuối trong giai đoạn được quản trị rõ. |

Như vậy, **không thể phân loại chỉ bằng số phân hệ đã mua**. Có doanh nghiệp sử dụng một sản phẩm mang tên “ERP” nhưng mới cài phần mềm. Ngược lại, dự án ERP theo giai đoạn có thể bắt đầu phạm vi hẹp nhưng vẫn triển khai đầy đủ cơ chế quản trị thay đổi và nghiệm thu cần thiết.

## 8. Các ngộ nhận thường gặp và cách kiểm tra

**Ngộ nhận 1: “Nhà cung cấp đã cài xong nên dự án ERP hoàn tất.”**  
Kiểm tra thêm bản đồ quy trình, người ký nghiệm thu nghiệp vụ, dữ liệu đã đối soát, kết quả UAT và kế hoạch hỗ trợ. Biên bản cài đặt chỉ xác nhận một hạng mục.

**Ngộ nhận 2: “Đổi phần mềm kế toán là đủ để các phòng ban cùng có một dữ liệu.”**  
Kiểm tra nguồn tạo đơn hàng, mã hàng, tình trạng tồn, phê duyệt mua hàng và lịch sử chỉnh sửa. Nếu các bộ phận vẫn lưu phiên bản khác nhau, vấn đề dữ liệu xuyên phòng ban chưa được giải quyết.

**Ngộ nhận 3: “Mua nhiều phân hệ nghĩa là đã tích hợp.”**  
Kiểm tra luồng giao dịch thực tế và cách khôi phục khi tích hợp lỗi; một sơ đồ sản phẩm hoặc danh sách module không chứng minh dữ liệu đã đi đúng.

**Ngộ nhận 4: “Dữ liệu chuyển xong khi số dòng nhập bằng số dòng xuất.”**  
Kiểm tra thêm giá trị, quan hệ, trạng thái và quy tắc nghiệp vụ. Đủ số dòng mà sai đơn vị tính, mã hàng hay kỳ ghi nhận vẫn gây sai nghiệp vụ.

**Ngộ nhận 5: “Người dùng sẽ tự thích nghi sau go-live.”**  
Kiểm tra quy trình mới, vai trò, tài liệu hướng dẫn, đào tạo, năng lực hỗ trợ và phương án xử lý ngoại lệ. Nếu không có người chịu trách nhiệm giải quyết sự cố liên phòng ban, rủi ro có thể chỉ xuất hiện khi hệ thống đã chạy thật.

## 9. Bộ câu hỏi dùng khi khởi động hoặc đánh giá một đề xuất “triển khai ERP”

Trước khi thông qua phạm vi hoặc nghiệm thu, nhóm dự án nên trả lời rõ:

1. **Vì sao làm?** Vấn đề kinh doanh nào cần thay đổi, chỉ số trước–sau được đo ra sao?
2. **Làm đến đâu?** Pháp nhân/chi nhánh, nhóm người dùng, quy trình, phân hệ, hệ thống ngoài và dữ liệu nào nằm trong phạm vi?
3. **Ai quyết định?** Ai sở hữu mỗi quy trình, ai duyệt gap/tùy biến, ai chịu trách nhiệm dữ liệu, ai ký UAT?
4. **Thế nào là đúng?** Có kịch bản từ đầu đến cuối và các tình huống ngoại lệ không; ai xác nhận kết quả?
5. **Đưa vào vận hành thế nào?** Dữ liệu được chốt/chuyển/đối soát ra sao; khi có lỗi tích hợp hoặc nghiệp vụ thì hỗ trợ và phương án quay lui thế nào?

Nếu hồ sơ dự án chỉ có danh sách máy chủ, giấy phép, màn hình và ngày cài đặt, yêu cầu **làm rõ mục tiêu nghiệp vụ**. Nếu hồ sơ chỉ có danh sách sổ và báo cáo kế toán, yêu cầu **làm rõ phạm vi ngoài kế toán** trước khi công bố là triển khai ERP toàn doanh nghiệp. Nếu dự án có đầy đủ quy trình, phân quyền, tích hợp, dữ liệu, kiểm thử và kế hoạch chuyển đổi, hãy nghiệm thu bằng **bằng chứng vận hành thực tế** theo đúng phạm vi đã phê duyệt.

## Ghi nhớ

- **Cài đặt** tạo năng lực sử dụng phần mềm về mặt kỹ thuật.
- **Thay hệ thống kế toán** chuyển năng lực ghi nhận, kiểm soát và báo cáo kế toán sang công cụ mới.
- **Triển khai ERP** tổ chức việc vận hành các quy trình thuộc phạm vi dự án trên hệ thống mới, có trách nhiệm liên phòng ban, dữ liệu nhất quán, kiểm soát, kiểm thử và hỗ trợ.
- Các hoạt động có thể **bao hàm nhau**, đặc biệt trong dự án ERP theo giai đoạn. Thành công được đánh giá theo **mục tiêu và tiêu chí đã cam kết**, không theo tên gọi phần mềm.
