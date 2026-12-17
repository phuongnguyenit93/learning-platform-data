# Xác nhận migration, đối soát và quyền truy cập production

## 1. Mục tiêu của quyết định go-live

Quyết định go-live xác nhận rằng hệ thống ERP đích, dữ liệu đã di chuyển, quyền truy cập production và năng lực vận hành đã đạt điều kiện để tiếp nhận giao dịch thật. Đây là quyết định nghiệp vụ và quản trị rủi ro, dựa trên bằng chứng từ đội kỹ thuật, chủ sở hữu quy trình và các đơn vị kiểm soát.

Một lượt migration chạy thành công về mặt kỹ thuật chưa đủ để cho phép go-live. Tệp được nạp có thể đúng cấu trúc nhưng vẫn gán sai đối tác, tài khoản, kho hoặc hạn thanh toán. Tổng Nợ/Có có thể cân nhưng khoản mở vẫn thuộc sai khách hàng. Tương tự, người dùng có thể đăng nhập production nhưng được cấp quyền quá rộng, thiếu quyền cần thiết hoặc có thể tự lập và tự phê duyệt giao dịch.

Quyết định cần trả lời bốn câu hỏi:

1. **Migration có đầy đủ và đúng không?** Dữ liệu trong phạm vi đã được nạp theo đúng khóa, số lượng, giá trị, trạng thái và quan hệ phụ thuộc chưa?
2. **Đối soát có đạt không?** Tổng kiểm soát và kiểm tra chi tiết có khớp với nguồn tại cùng thời điểm, cùng phạm vi và cùng quy tắc không?
3. **Production có an toàn không?** Người dùng, tài khoản dịch vụ, phân quyền, tích hợp, giám sát, sao lưu và hỗ trợ đã được xác nhận chưa?
4. **Tổ chức có thể vận hành hoặc phục hồi không?** Chủ nghiệp vụ đã ký, nhân sự trực sẵn sàng và phương án xử lý sự cố còn khả thi không?

Kết quả phải là một quyết định rõ ràng: **GO**, **NO-GO** hoặc **GO có điều kiện** trong phạm vi rủi ro được phê duyệt. Không dùng trạng thái “gần xong” thay cho quyết định.

## 2. Phân biệt hoàn tất migration, nghiệm thu dữ liệu và go-live

Ba trạng thái liên quan nhưng không đồng nghĩa:

| Trạng thái | Câu hỏi chính | Bằng chứng |
|---|---|---|
| Migration hoàn tất | Công cụ đã xử lý các đối tượng như thế nào? | Mã lượt chạy, số dòng đọc/nạp/từ chối, nhật ký lỗi |
| Nghiệm thu dữ liệu | Dữ liệu đích có đúng nguồn và quy tắc nghiệp vụ không? | Đối soát tổng và chi tiết, báo cáo chênh lệch, xác nhận chủ dữ liệu |
| Go-live được phê duyệt | Có thể mở production cho giao dịch thật một cách kiểm soát không? | Biên bản go/no-go, phân quyền, kết nối, vận hành, phục hồi và chữ ký |

Một lượt chạy có thể kết thúc thành công nhưng vẫn có bản ghi bị từ chối hoặc ánh xạ sai. Trạng thái thành công của công cụ chỉ mô tả kết quả xử lý theo quy tắc của công cụ; nó không thay thế xác nhận nghiệp vụ.

Dữ liệu có thể đã được nghiệm thu nhưng chưa đủ điều kiện mở production nếu phân quyền chưa hoàn tất, kết nối chưa kiểm thử, tác vụ nền chưa được kiểm soát hoặc không có nhân sự hỗ trợ tại thời điểm mở hệ thống.

Quyết định go-live phải dựa trên cùng phiên bản dữ liệu, cùng môi trường đích và cùng mã lượt chạy. Nếu sau đối soát có thay đổi dữ liệu, ánh xạ, cấu hình hoặc quyền truy cập, cần xác định phần kiểm tra nào phải chạy lại trước khi ký.

## 3. Thiết lập tiêu chí go/no-go

Ban chỉ đạo cần phê duyệt tiêu chí go/no-go trước ngày chuyển đổi. Tiêu chí phải cụ thể theo quy trình và rủi ro, không đặt ngưỡng tùy ý vào phút cuối.

| Nhóm điều kiện | Điều cần xác nhận | Bằng chứng |
|---|---|---|
| Phạm vi migration | Đối tượng, công ty, kho, kỳ và trạng thái đúng phạm vi | Danh sách phạm vi, phiên bản mapping |
| Tính đầy đủ | Không thiếu dữ liệu bắt buộc; bản ghi từ chối đã được xử lý | Báo cáo số dòng nguồn/đích, danh sách từ chối |
| Tính chính xác | Khóa, đối tác, tài khoản, hạn thanh toán, số lượng và giá trị đúng | Đối soát theo khóa và chứng từ |
| Số dư và kế toán | Nợ/Có, tài khoản đối chiếu, công nợ và số dư được xác nhận | Trial balance, báo cáo công nợ |
| Kho và tài sản | Số lượng, đơn vị tính, vị trí, nguyên giá và hao mòn đúng | Báo cáo tồn kho, danh mục tài sản |
| Phân quyền production | Người dùng đúng vai trò; quyền nhạy cảm và SoD được kiểm tra | Ma trận vai trò, kết quả kiểm thử quyền |
| Tích hợp và vận hành | Kết nối, giao diện, tác vụ nền, hàng đợi và giám sát sẵn sàng | Kiểm thử đầu-cuối, nhật ký, cảnh báo |
| Phục hồi | Điểm phục hồi hợp lệ, thời gian phục hồi đã diễn tập | Mã backup/restore, biên bản thử |
| Con người và hỗ trợ | Chủ quy trình, người trực và đầu mối quyết định có mặt | Lịch trực, danh sách liên hệ |
| Phê duyệt | Người có thẩm quyền đã xem bằng chứng và ký | Biên bản go/no-go |

### 3.1. Điều kiện chặn

Các lỗi sau phải được coi là điều kiện chặn, dù tổng số liệu vẫn cân:

- Khóa đối tượng bị gán nhầm đối tác, tài khoản, công ty, kho hoặc vị trí.
- Thiếu hoặc trùng khoản mở, số lượng, giá trị hay chứng từ bắt buộc.
- Không giải thích được chênh lệch trọng yếu.
- Người dùng có quyền vượt thẩm quyền hoặc xung đột nhiệm vụ nghiêm trọng.
- Tài khoản quản trị, tài khoản dịch vụ hoặc kết nối production chưa được kiểm soát.
- Không có bản phục hồi khả dụng hoặc không đủ thời gian phục hồi trong cửa sổ cho phép.
- Chủ nghiệp vụ từ chối ký số liệu hoặc ban chỉ đạo chưa quyết định.
- Không còn đủ thời gian sửa, kiểm chứng và đưa hệ thống đã xác minh trở lại phục vụ.

Không chuyển điều kiện chặn thành “rủi ro chấp nhận được” chỉ bằng một ghi chú. Ngoại lệ cần đúng người phê duyệt, đánh giá tác động, kiểm soát bù và thời hạn cụ thể. Sai số dư trọng yếu, quyền truy cập hoặc tuân thủ thường không phù hợp để chấp nhận như ngoại lệ.

### 3.2. GO có điều kiện

GO có điều kiện chỉ phù hợp khi việc còn lại có phạm vi rõ, không làm sai số liệu hoặc mất kiểm soát, có biện pháp bù và có chủ sở hữu. Ví dụ: một báo cáo phụ chưa hoàn thiện nhưng đã có báo cáo thay thế được chủ sở hữu chấp thuận.

Mỗi điều kiện phải ghi nội dung còn thiếu, phạm vi ảnh hưởng, lý do không ngăn cản vận hành an toàn, kiểm soát tạm thời, người chịu trách nhiệm, thời hạn, cách xác minh và người phê duyệt.

Không dùng GO có điều kiện để mở production khi dữ liệu tài chính trọng yếu chưa đối soát, quyền production chưa kiểm soát hoặc phương án phục hồi chưa sẵn sàng.

## 4. Đối soát migration theo nhiều lớp

Đối soát cần đi từ tổng thể đến chi tiết. Mỗi lớp kiểm tra một loại rủi ro khác nhau.

### 4.1. Số lượng và trạng thái bản ghi

Với mỗi đối tượng, so sánh số lượng nguồn thuộc phạm vi, số lượng hợp lệ được chọn để nạp, số lượng nạp thành công, bị từ chối, bỏ qua theo quy tắc, trùng hoặc cập nhật, và số lượng bản ghi đích sau lượt chạy.

Phải giải thích được quan hệ giữa các nhóm. Không mặc định số bản ghi nạp thành công bằng tổng nguồn nếu có bản ghi bị loại hoặc ngoại lệ. Mỗi bản ghi bị loại cần có lý do và phê duyệt nếu thuộc phạm vi bắt buộc.

Đối với lần chạy lại, phải chứng minh không tạo bản ghi trùng. Nếu phương án không hỗ trợ chạy lặp an toàn, cần đặt lại hoặc đảo hợp lệ trước khi chạy lại. Không nạp chồng tập khoản mở mới lên tập khoản cũ bị sai.

### 4.2. Khóa và quan hệ

Kiểm tra từng khóa nguồn sang khóa đích:

- Khóa nguồn được bảo toàn và duy nhất trong phạm vi.
- Khóa đích đúng loại đối tượng và đúng công ty/đơn vị.
- Quan hệ đối tác, chứng từ, tài khoản, kho, vị trí và đơn vị tính chính xác.
- Quan hệ một-nhiều hoặc nhiều-một được cho phép và có quy tắc rõ.
- Không có hai khóa độc lập bị chuẩn hóa thành cùng một khóa.
- Bản ghi cha được tạo trước bản ghi con theo thứ tự phụ thuộc.
- Bản ghi bị từ chối được theo dõi và xử lý đúng thứ tự.

Đối soát khóa quan trọng hơn việc chỉ so tổng tiền. Nếu khoản phải thu bị gán sang sai khách hàng, tổng công nợ vẫn có thể đúng nhưng tuổi nợ, hạn thanh toán và báo cáo theo đối tác sẽ sai.

### 4.3. Giá trị và số lượng

So sánh theo cùng đơn vị, tiền tệ, thời điểm và phạm vi: tổng tiền theo loại đối tượng/tài khoản; công nợ theo đối tác/chứng từ; tồn kho theo vật tư/kho/vị trí/đơn vị tính; nguyên giá, hao mòn và giá trị còn lại của tài sản; số dư ngân hàng theo sao kê; số dư tài khoản đối chiếu và sổ cái.

Với số lượng, kiểm tra cả đơn vị tính cơ sở và hệ số quy đổi. Không chỉ so tổng giá trị nếu số lượng hoặc đơn vị bị sai.

Với tài sản, phân biệt nguyên giá, hao mòn lũy kế và giá trị còn lại. Không nhập thêm giá trị còn lại vào sổ cái nếu nguyên giá và hao mòn đã được phản ánh.

Với khoản mở, nếu nạp từng khoản làm phát sinh số dư tài khoản đối chiếu thì không nạp thêm số dư tổng tương ứng.

### 4.4. Nghiệp vụ và tổng thể

Chủ quy trình kiểm tra mẫu hoặc toàn bộ giao dịch trọng yếu:

- Phải thu: đối tác, chứng từ, ngày chứng từ, hạn thanh toán, số tiền và tuổi nợ.
- Phải trả: nhà cung cấp, chứng từ, hạn thanh toán và trạng thái.
- Kho: vật tư, đơn vị tính, kho/vị trí, số lượng và giá trị.
- Tài sản: mã tài sản, nguyên giá, hao mòn và giá trị còn lại.
- Tiền gửi: tài khoản ngân hàng, số dư và sao kê.
- Kế toán: tài khoản, kỳ, số dư Nợ/Có và tài khoản đối chiếu.

Mẫu cần được chọn theo rủi ro, gồm khoản giá trị lớn, quá hạn, dữ liệu chỉnh sửa, khóa gần giống nhau và bản ghi bị từ chối rồi tải lại. Nếu chỉ kiểm tra mẫu, ghi rõ cách chọn, số lượng, độ bao phủ và giới hạn kết luận.

Sau kiểm tra chi tiết, đối chiếu tổng Nợ/Có, công nợ với tài khoản kiểm soát, tồn kho với tài khoản tồn kho, tài sản với tài khoản tài sản/hao mòn, tiền gửi với sao kê và số lượng bản ghi theo trạng thái. Tổng thể cân bằng không thay thế kiểm tra chi tiết; kiểm tra vài dòng đúng cũng không thay thế đối chiếu tổng thể.

## 5. Diễn tập CD-09: kiểm tra migration và nghiệm thu

Tình huống CT09 dùng VND, giờ Việt Nam, chốt nguồn lúc 20:00 ngày 30/09/2026. Môi trường đích là môi trường thử có thể đặt lại. Các số tiền dưới đây tính bằng triệu đồng.

Hai phương án chuyển đổi có công cụ và nhật ký riêng. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi. Mã lượt chạy, dữ liệu, nhật ký và bằng chứng của từng phương án phải được giữ riêng.

### 5.1. Bộ số liệu

| Khóa nguồn | Khóa đích đúng | Loại | Giá trị | Dữ kiện kiểm tra |
|---|---|---|---:|---|
| AR-01 | BP-A | Phải thu | 80 | Khách A-09, hạn 25/09, đã quá hạn |
| AR-02 | BP-B | Phải thu | 50 | Khách B-09, hạn 12/10, chưa đến hạn |
| AP-01 | BP-C | Phải trả | 70 | Chưa thanh toán |
| ST-01 | PL1/K01/M01/L01 | Tồn kho | 60 | 100 chiếc × 600.000 đồng |
| FA-01 | TS-01 | Tài sản | 90 | Nguyên giá 120, hao mòn lũy kế 30 |
| BK-01 | NH-01 | Tiền gửi | 40 | Đã đối chiếu sao kê |

Bảng cân đối thử tại nguồn:

- Bên Nợ: phải thu 130, tồn kho 60, nguyên giá 120 và tiền 40.
- Bên Có: hao mòn lũy kế 30, phải trả 70 và vốn 250.
- Tổng Nợ = 350; tổng Có = 350.

Giá trị còn lại của tài sản là 90 (120 trừ 30). Dòng tài sản nguồn thể hiện giá trị còn lại; không ghi thêm 90 vào sổ cái. Nếu khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

Các tổng trên chỉ là kiểm tra tổng thể. Muốn ký nghiệm thu, phải đối chiếu từng khoản AR-01, AR-02, AP-01, ST-01, FA-01 và BK-01 với đúng khóa đích và thuộc tính nghiệp vụ.

### 5.2. R1: tổng đúng nhưng sai đối tác

Ở lượt R1, quy tắc chuẩn hóa rút A-09 và B-09 thành cùng khóa 09. Bảng ánh xạ bị sửa tay nhưng ghép nhầm AR-01 sang BP-B và AR-02 sang BP-A.

| Đối tác | Nguồn đúng | R1 nhận | Chênh lệch đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

R1 vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. Tuy nhiên, AR-01 trị giá 80 của A-09, hạn 25/09 và đã quá hạn, lại nằm ở BP-B. AR-02 trị giá 50 của B-09, hạn 12/10 và chưa đến hạn, lại nằm ở BP-A.

Đây là lỗi trọng yếu về đối tác và tuổi nợ. Không phê duyệt go-live chỉ dựa trên tổng 130 hoặc tổng Nợ/Có 350. Giữ nhật ký R1, đánh dấu hai dòng sai và ghi nguyên nhân chuẩn hóa khóa.

Điều kiện chấp nhận là không lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào. Đối soát theo đối tác, chứng từ, hạn thanh toán và tài khoản trước khi ký.

### 5.3. R2: chạy lại có kiểm soát

Trước R2:

1. Giữ nguyên nhật ký và kết quả R1.
2. Đánh dấu hai dòng sai, cập nhật bảng ánh xạ ở phiên bản mới có người kiểm tra.
3. Sửa quy tắc để A-09 và B-09 không bị gộp.
4. Đặt lại môi trường hoặc thực hiện thủ tục đảo hợp lệ.
5. Xác nhận các khoản R1 đã được xử lý, không cộng vào kết quả mới.
6. Chạy lại cùng đầu vào và xác nhận đúng một dòng cho mỗi khóa nguồn.
7. Đối chiếu theo đối tác, chứng từ, hạn thanh toán, tài khoản, số lượng và giá trị.

Không nạp chồng hai khoản mới lên hai khoản sai. Nếu có hai dòng cho một khóa nguồn, R2 chưa đạt dù tổng tiền vẫn bằng 130.

Trong nhánh thử riêng, bỏ trường bắt buộc của BP-B để kiểm tra đối tượng bị từ chối và thứ tự tải lại. Nhánh này phải có mã lượt chạy và nhật ký riêng, không trộn vào kết quả nghiệm thu chính.

### 5.4. Giao dịch thử sau R2

Trong bản sao sau R2, thử thu 20 triệu cho AR-01. Kết quả mong đợi:

- BP-A còn phải thu 60.
- BP-B vẫn còn phải thu 50.
- Tiền gửi tăng từ 40 lên 60.

Giao dịch thử không thuộc ảnh số dư tại mốc 20:00 ngày 30/09/2026. Loại nó khỏi biên bản số dư lúc chốt và trình bày riêng trong báo cáo kiểm thử.

### 5.5. Kết luận dữ liệu

R1 là **NO-GO** vì khoản phải thu bị gán sai đối tác, dù tổng tiền và sổ cái cân. R2 chỉ có thể được nghiệm thu khi khóa đúng, không trùng dòng, không lệch số lượng/tiền và kiểm tra chi tiết đạt. Giao dịch thử sau R2 phải cho kết quả 60 ở BP-A, 50 ở BP-B và tiền gửi 60, nhưng tách khỏi ảnh chốt.

Đây mới là kết luận về dữ liệu. Quyết định production còn cần kiểm tra phân quyền, kết nối, phục hồi, người trực và chữ ký của chủ sở hữu.

## 6. Xác nhận quyền truy cập production

Production là môi trường ghi nhận giao dịch thật. Quyền truy cập cần được kiểm tra theo vai trò công việc, phạm vi tổ chức và nguyên tắc tối thiểu cần thiết.

### 6.1. Danh tính và danh sách người dùng

Đối chiếu tài khoản với danh sách nhân sự và vai trò đã phê duyệt:

- Người dùng còn làm việc và có nhiệm vụ trong phạm vi.
- Đơn vị, công ty, nhà máy, kho và phạm vi dữ liệu đúng.
- Tài khoản nghỉ việc, chuyển bộ phận hoặc không còn trách nhiệm đã được khóa hoặc điều chỉnh.
- Tài khoản dùng chung được loại bỏ hoặc có kiểm soát đặc biệt được phê duyệt.
- Tài khoản thử nghiệm không được dùng như tài khoản production.
- Tài khoản dịch vụ có chủ sở hữu, mục đích, phạm vi quyền và cách quản lý thông tin xác thực rõ ràng.

Không dùng danh sách tài khoản được tạo làm bằng chứng duy nhất. Phải kiểm tra người dùng thực sự cần quyền nào để thực hiện nhiệm vụ.

### 6.2. Vai trò và quyền nghiệp vụ

| Vai trò | Quyền thường cần | Kiểm tra quan trọng |
|---|---|---|
| Người tạo yêu cầu | Tạo và xem yêu cầu thuộc phạm vi | Không tự phê duyệt nếu quy định yêu cầu tách biệt |
| Người phê duyệt | Phê duyệt/từ chối theo hạn mức và đơn vị | Không vượt hạn mức hoặc phạm vi |
| Nhân viên kho | Ghi nhận nhập/xuất/điều chuyển theo kho | Không tự thay đổi dữ liệu chủ nhạy cảm |
| Kế toán công nợ | Ghi nhận và đối chiếu công nợ | Quyền sửa đối tác/tài khoản phải được kiểm soát |
| Kế toán tổng hợp | Ghi sổ và nghiệp vụ được giao | Quyền mở/đóng kỳ và bút toán điều chỉnh cần hạn chế |
| Quản trị hệ thống | Cấu hình và vận hành kỹ thuật | Không mặc nhiên có quyền phê duyệt nghiệp vụ |
| Tài khoản tích hợp | Giao tiếp giữa các hệ thống | Chỉ truy cập API/đối tượng được phê duyệt |

Ma trận thực tế phải dựa trên thiết kế ERP và chính sách tổ chức. Không sao chép quyền từ môi trường kiểm thử sang production mà không rà soát người dùng, phạm vi và vai trò.

### 6.3. Phân tách nhiệm vụ (SoD)

Phân tách nhiệm vụ giúp tránh việc một cá nhân tự khởi tạo, phê duyệt, ghi nhận và che giấu cùng một giao dịch. Các xung đột cần kiểm tra:

- Tạo nhà cung cấp và phê duyệt thanh toán cho nhà cung cấp đó.
- Tạo đơn mua và phê duyệt đơn vượt thẩm quyền.
- Nhập kho và tự điều chỉnh tồn không qua kiểm tra.
- Lập và phê duyệt bút toán điều chỉnh.
- Tạo người dùng và tự cấp quyền quản trị.
- Thay đổi dữ liệu chủ và thực hiện giao dịch dùng dữ liệu đó mà không có kiểm tra độc lập.

Nếu đơn vị nhỏ cần một người kiêm nhiệm, phải có kiểm soát bù như phê duyệt độc lập, báo cáo ngoại lệ hằng ngày hoặc rà soát sau giao dịch. Kiểm soát bù cần có người thực hiện, tần suất và bằng chứng.

### 6.4. Tài khoản đặc quyền và dịch vụ

Trước go-live, xác nhận:

- Tài khoản quản trị có chủ sở hữu và người phê duyệt.
- Quyền đặc quyền được cấp theo thời hạn và nhu cầu.
- Không dùng tài khoản quản trị chung cho công việc thường ngày.
- Tài khoản khẩn cấp có quy trình kích hoạt, ghi nhật ký và rà soát sau sử dụng.
- Tài khoản dịch vụ chỉ có quyền cần thiết và không có quyền tương tác người dùng nếu không cần.
- Thông tin xác thực, khóa API và chứng thư được lưu theo chính sách bảo mật.
- Nhật ký truy cập và thay đổi quyền được bật, lưu giữ và có người theo dõi.

Không đưa mật khẩu hoặc khóa truy cập vào biên bản go-live. Biên bản chỉ ghi mã tham chiếu, chủ sở hữu, trạng thái và bằng chứng xác nhận.

### 6.5. Kiểm thử quyền

Kiểm tra cả trường hợp được phép và bị từ chối:

1. Người đúng vai trò thực hiện được tác vụ cần thiết.
2. Người không có vai trò không thể mở hoặc sửa đối tượng ngoài phạm vi.
3. Người phê duyệt chỉ phê duyệt giao dịch trong hạn mức.
4. Người dùng không thể tự phê duyệt giao dịch của mình nếu SoD cấm.
5. Tài khoản dịch vụ chỉ truy cập endpoint và đối tượng đã phê duyệt.
6. Tài khoản quản trị không bị dùng thay tài khoản nghiệp vụ.
7. Thay đổi quyền được ghi nhận và truy vết được.

Kiểm thử bằng tài khoản đại diện đã được phê duyệt, trong môi trường và thời điểm cho phép. Không dùng tài khoản cá nhân của người khác hoặc truy cập dữ liệu ngoài phạm vi.

## 7. Xác nhận production và năng lực vận hành

Dữ liệu và quyền đúng vẫn chưa đủ nếu hệ thống không thể vận hành ổn định.

### 7.1. Ứng dụng và cấu hình

- Phiên bản và cấu hình production đúng với bản được nghiệm thu.
- Luồng phê duyệt, tài khoản, kỳ kế toán, thuế, tiền tệ và đơn vị được xác nhận.
- Tham số không tự ý thay đổi sau kiểm thử cuối.
- Thay đổi sau kiểm thử có mã yêu cầu, đánh giá tác động và kiểm tra lại.

### 7.2. Kết nối và giao diện

- Kết nối tới hệ thống liên quan hoạt động.
- Chứng thư, endpoint, quyền và thông tin xác thực còn hiệu lực.
- Tác vụ nền và lịch chạy được bật theo kế hoạch.
- Hàng đợi không còn bản tin lỗi chưa có người xử lý.
- Cơ chế chống gửi lặp được xác nhận cho giao dịch có nguy cơ gửi lại.
- Người trực biết cách dừng, cách ly và khởi động lại giao diện theo runbook.

### 7.3. Giám sát và hỗ trợ

- Dashboard kỹ thuật và nghiệp vụ sẵn sàng.
- Cảnh báo lỗi đăng nhập, hàng đợi, giao dịch bị từ chối và tác vụ nền có người nhận.
- Help desk có phân loại sự cố và kênh chuyển cấp.
- Danh sách người trực có thông tin liên hệ và thời gian trực.
- Chủ quy trình biết cách xử lý giao dịch treo hoặc ngoại lệ.
- Sự cố có thể liên kết với mã giao dịch.

### 7.4. Sao lưu và phục hồi

- Bản sao lưu hoặc điểm phục hồi phù hợp mốc chuyển đổi.
- Quyền phục hồi được giới hạn và có người chịu trách nhiệm.
- Thời gian khôi phục và xác minh đã được diễn tập.
- Sau phục hồi, có bước kiểm tra số dư, người dùng, kết nối và tác vụ.
- Mốc cuối để quyết định quay lui đã được tính và phê duyệt.

## 8. Tổ chức cuộc họp go/no-go

Cuộc họp phải dựa trên hồ sơ chuẩn bị trước, không phải buổi trình bày cảm tính.

### 8.1. Hồ sơ đầu vào

Tối thiểu cần có phạm vi migration và phiên bản dữ liệu; báo cáo lượt chạy, số dòng thành công/từ chối/bỏ qua; báo cáo đối soát số lượng, khóa, giá trị và nghiệp vụ; danh sách chênh lệch; ma trận quyền production và kết quả kiểm thử; trạng thái cấu hình, tích hợp, tác vụ nền, giám sát; xác nhận phục hồi; lịch trực và danh sách điều kiện còn mở.

### 8.2. Trình tự ra quyết định

1. Chủ dữ liệu xác nhận dữ liệu nguồn và ảnh chốt.
2. Đội migration trình bày kết quả từng lượt chạy, bản ghi từ chối và cách xử lý.
3. Tài chính, kho và chủ quy trình xác nhận đối soát.
4. IT/security xác nhận quyền production, tích hợp, giám sát và bảo mật.
5. Vận hành xác nhận khả năng hỗ trợ, phục hồi và thời gian.
6. Quản lý dự án tổng hợp điều kiện đạt, điều kiện chưa đạt và rủi ro.
7. Ban chỉ đạo ra quyết định và ghi rõ thời điểm hiệu lực.

Mỗi bên nêu rõ đạt, không đạt hoặc đạt có điều kiện, kèm bằng chứng. Không chuyển ý kiến im lặng thành đồng ý. Nếu người có thẩm quyền vắng mặt, cần người được ủy quyền hợp lệ hoặc hoãn quyết định.

### 8.3. Nội dung biên bản quyết định

| Trường | Nội dung |
|---|---|
| Mã quyết định | Mã duy nhất của cuộc họp/lần quyết định |
| Hệ thống và môi trường | ERP, tenant, công ty và production |
| Mốc dữ liệu | Ngày giờ, múi giờ, mã snapshot |
| Migration run | Mã lượt chạy và phiên bản mapping |
| Kết quả đối soát | Tổng thể, chi tiết và danh sách ngoại lệ |
| Quyền production | Phiên bản ma trận quyền và kết quả kiểm thử |
| Vận hành | Kết nối, tác vụ, giám sát, hỗ trợ và phục hồi |
| Quyết định | GO, GO có điều kiện hoặc NO-GO |
| Điều kiện và hạn | Việc còn mở, chủ sở hữu, hạn và cách đóng |
| Thời điểm hiệu lực | Khi nào được mở giao dịch |
| Chữ ký | Chủ dữ liệu, chủ nghiệp vụ, IT/security, vận hành, ban chỉ đạo |

Biên bản quyết định dự án được lưu riêng với nhật ký kỹ thuật và báo cáo xác nhận nghiệp vụ. Ba loại bằng chứng cần liên kết nhưng phục vụ mục đích khác nhau.

## 9. Ra quyết định theo thời gian còn lại: CD-09

Tình huống CT09 đặt mốc chốt nguồn 20:00 ngày 30/09/2026 và hạn đưa hệ thống đã xác minh trở lại phục vụ lúc 00:00 ngày 01/10. Mọi thời gian là giờ Việt Nam.

### 9.1. Cửa sổ quay lui

Quay lui cần 45 phút khôi phục, 15 phút xác minh và 15 phút dự phòng, tổng cộng 75 phút. Từ hạn 00:00 lùi lại 75 phút, mốc quyết định cuối để bắt đầu quay lui là 22:45 ngày 30/09.

22:45 không phải giờ hoàn tất khôi phục; đó là giờ muộn nhất phải bắt đầu để còn đủ thời gian khôi phục, xác minh và dự phòng trước hạn 00:00.

### 9.2. Quyết định tại lượt R1

- 20:00–20:30: khóa giao dịch, dừng tác vụ và giao diện, chụp số dư nguồn, xác nhận bản phục hồi.
- 20:30–21:40: chuẩn hóa khóa, nạp dữ liệu chủ, số dư và khoản mở.
- 21:40–22:10: đối chiếu R1 và phát hiện hai khóa khách hàng bị hoán đổi.
- 22:10: ước lượng sửa và chạy R2 mất 40 phút; kiểm chứng mất 20 phút.
- 00:00 ngày 01/10: hạn đưa hệ thống đã xác minh trở lại phục vụ.

Nếu tiếp tục theo ước lượng ban đầu, R2 chỉ được xác nhận lúc 23:10. Từ 23:10 đến 00:00 chỉ còn 50 phút, ngắn hơn 75 phút cần để quay lui, xác minh và dự phòng. Trưởng vận hành báo không còn đủ cửa sổ dự phòng; chủ nghiệp vụ không ký số liệu R1. Ban chỉ đạo quyết định hoãn và bắt đầu khôi phục trước hoặc tại 22:45.

**Kết luận lượt này: NO-GO và quay lui theo mốc đã phê duyệt.** Không chờ đến 23:10 mới quyết định vì khi đó đã vượt mốc bắt đầu quay lui an toàn.

### 9.3. Lần diễn tập độc lập tiếp theo

Ở lần diễn tập độc lập tiếp theo, R2 đúng khóa và giao dịch thử hoàn tất trước 22:35. Đây là lần diễn tập riêng, không cộng thời gian hoặc kết quả của lượt R1 vào lượt này.

R2 đúng khóa là điều kiện cần. Chỉ phê duyệt khi số dư, phân quyền, kết nối, khả năng phục hồi và nhân sự trực đều được xác nhận. Hoàn thành trước 22:35 không tự động có nghĩa là GO; ban chỉ đạo vẫn phải xem xét các điều kiện và chữ ký.

### 9.4. Đơn ngoại tuyến OFF-09

OFF-09 phát sinh lúc 21:55, sau mốc chốt 20:00. Đơn này không thuộc ảnh số dư chốt. Ghi vào sổ ngoại lệ và nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch:

- Nếu tiếp tục go-live, nhập trên ERP đích.
- Nếu quay lui, nhập trên hệ thống nguồn sau khi phục hồi và mở lại.

Trước khi nhập, xác nhận đơn chưa tồn tại trên hệ thống còn lại. Không cộng OFF-09 vào biên bản số dư lúc chốt 20:00.

## 10. Vai trò và thẩm quyền

| Vai trò | Trách nhiệm |
|---|---|
| Chủ sở hữu dữ liệu | Xác nhận phạm vi, ảnh chốt, khóa và chất lượng dữ liệu |
| Trưởng tài chính | Ký đối chiếu công nợ và sổ cái |
| Trưởng kho | Ký số lượng và giá trị tồn kho |
| Chủ sở hữu quy trình | Xác nhận luồng nghiệp vụ, trạng thái và ngoại lệ |
| Đội migration/data | Cung cấp nhật ký, kết quả nạp, mapping và báo cáo chênh lệch |
| IT/security | Xác nhận quyền production, kết nối, bảo mật và giám sát |
| Trưởng vận hành | Xác nhận thời gian, khả năng phục hồi và nhân sự trực |
| Quản lý dự án | Tổng hợp trạng thái, điều kiện mở và rủi ro |
| Ban chỉ đạo | Quyết định GO/NO-GO/GO có điều kiện và chịu trách nhiệm cuối |

Trong CD-09, trưởng tài chính ký đối chiếu công nợ và sổ cái; trưởng kho ký lượng và giá trị; trưởng vận hành xác nhận thời gian cùng khả năng phục hồi; ban chỉ đạo ký quyết định cuối. Các chữ ký không thay thế nhau.

## 11. Sau quyết định GO: mở production có kiểm soát

Khi quyết định GO đã được ký, thực hiện theo runbook:

1. Xác nhận mã quyết định và thời điểm hiệu lực.
2. Mở quyền cho nhóm người dùng theo danh sách đã phê duyệt.
3. Kiểm tra đăng nhập và tác vụ đại diện theo vai trò.
4. Bật giao diện và tác vụ nền theo thứ tự đã kiểm thử.
5. Mở giao dịch theo thông báo cutover.
6. Theo dõi giao dịch đầu tiên ở quy trình trọng yếu.
7. Kiểm tra hàng đợi, lỗi, số dư và báo cáo.
8. Ghi nhận ngoại lệ sau cut-off như OFF-09 và xác nhận nhập đúng một lần.
9. Tổ chức họp theo dõi trong giai đoạn hỗ trợ tăng cường.
10. Theo dõi điều kiện GO có điều kiện cho đến khi đóng.

Không mở đồng loạt mọi quyền và giao diện nếu runbook quy định mở theo nhóm hoặc theo trình tự. Mở quyền gắn với danh sách người dùng; mở giao dịch gắn với quyết định chính thức.

### 11.1. Theo dõi sau mở

Theo dõi lỗi đăng nhập; giao dịch được tạo, duyệt, ghi sổ và hoàn tất; giao dịch bị từ chối/treo; hàng đợi và tác vụ nền; lỗi tích hợp; chênh lệch số dư/số lượng; yêu cầu hỗ trợ; tài khoản đặc quyền và thay đổi quyền; giao dịch ngoại tuyến đã nhập.

Các giao dịch đầu tiên của quy trình trọng yếu nên được chủ nghiệp vụ kiểm tra cùng đội vận hành. Nếu có sai lệch ảnh hưởng số dư hoặc quyền, kích hoạt quy trình sự cố và đánh giá lại điều kiện vận hành.

## 12. Khi nào phải NO-GO hoặc quay lui?

NO-GO nghĩa là chưa mở production theo kế hoạch. Quay lui là khôi phục hệ thống về trạng thái vận hành đã xác định. Có thể ra quyết định NO-GO trước khi nguồn bị thay đổi và khi đó chưa cần phục hồi; nếu nguồn đã bị khóa hoặc thay đổi trạng thái, cần runbook quay lui.

Các tình huống thường dẫn đến NO-GO:

- Dữ liệu trọng yếu chưa đối soát hoặc có khóa sai.
- Bản ghi trùng, thiếu hoặc từ chối chưa được giải thích.
- Phân quyền chưa xác nhận hoặc có xung đột nhiệm vụ nghiêm trọng.
- Kết nối production hoặc tác vụ nền chưa ổn định.
- Không đủ nhân sự trực hoặc kênh hỗ trợ.
- Khả năng phục hồi chưa được chứng minh.
- Chủ nghiệp vụ không ký hoặc ban chỉ đạo chưa phê duyệt.
- Thời gian còn lại không đủ sửa lỗi, kiểm chứng và phục hồi.

Nếu quay lui, ghi nhận thời điểm, người quyết định, điểm phục hồi, các bước thực hiện, kết quả xác minh và trạng thái mở lại nguồn. Giao dịch phát sinh sau cut-off phải được nhập đúng một lần trên hệ thống được chọn sau khi mở lại.

Không cố sửa lỗi production bằng thao tác trực tiếp không phê duyệt chỉ để giữ lịch. Nếu tiếp tục sửa và go-live, phải có ước lượng, kiểm tra lại đầy đủ và xác nhận cửa sổ phục hồi vẫn đáp ứng.

## 13. Danh sách kiểm tra

### Trước cuộc họp go/no-go

- [ ] Phạm vi migration, snapshot, phiên bản mapping và mã lượt chạy đã xác định.
- [ ] Số lượng nguồn/đích, bản ghi từ chối và bản ghi trùng đã giải thích.
- [ ] Khóa nguồn/đích, đối tác, chứng từ và tổ chức đã kiểm tra.
- [ ] Số dư, số lượng, giá trị, tài khoản và khoản mở đã đối soát.
- [ ] Không cộng trùng khoản mở và số dư tổng.
- [ ] Chủ dữ liệu và chủ nghiệp vụ đã ký.
- [ ] Ma trận quyền production và kiểm tra SoD đã hoàn tất.
- [ ] Tài khoản quản trị, dịch vụ và khẩn cấp đã được kiểm soát.
- [ ] Kết nối, giao diện, tác vụ nền, hàng đợi và giám sát sẵn sàng.
- [ ] Sao lưu, phục hồi và mốc quay lui đã xác nhận.
- [ ] Nhân sự trực, help desk và người ra quyết định có mặt.
- [ ] Điều kiện còn mở có chủ sở hữu và thời hạn.

### Trong cuộc họp

- [ ] Từng chủ sở hữu báo cáo đạt/không đạt kèm bằng chứng.
- [ ] Mọi chênh lệch có kết luận và người phê duyệt.
- [ ] Điều kiện chặn được xử lý hoặc quyết định NO-GO.
- [ ] GO có điều kiện có kiểm soát bù, thời hạn và chủ sở hữu.
- [ ] Ban chỉ đạo ghi rõ quyết định, hiệu lực và chữ ký.

### Trước khi mở production

- [ ] Danh sách tài khoản khớp vai trò thực tế.
- [ ] Quyền được cấp theo nguyên tắc tối thiểu cần thiết.
- [ ] Tài khoản dịch vụ và đặc quyền đã được kiểm tra.
- [ ] Kiểm thử quyền cho phép và từ chối đã đạt.
- [ ] Giao diện và tác vụ mở theo runbook.
- [ ] Người trực sẵn sàng nhận sự cố.
- [ ] OFF-09 và giao dịch ngoại tuyến có quy tắc nhập đúng một lần.

### Sau khi mở

- [ ] Giao dịch đầu tiên của quy trình trọng yếu được kiểm tra.
- [ ] Hàng đợi, tác vụ nền và kết nối được theo dõi.
- [ ] Số dư và báo cáo trọng yếu được kiểm tra lại.
- [ ] Sự cố và ngoại lệ có mã, chủ sở hữu và thời hạn.
- [ ] Điều kiện GO có điều kiện được theo dõi đến khi đóng.
- [ ] Nhật ký kỹ thuật, xác nhận nghiệp vụ và biên bản quyết định được lưu liên kết.

## 14. Kết luận

Quyết định go-live xác nhận migration đã được nghiệm thu, dữ liệu được đối soát ở cấp tổng thể và chi tiết, quyền production đúng với trách nhiệm và tổ chức có thể vận hành hoặc phục hồi trong giới hạn được phê duyệt. Trạng thái thành công của công cụ migration, tổng Nợ/Có cân hoặc khả năng đăng nhập không đủ để thay thế các xác nhận này.

CD-09 cho thấy R1 có tổng công nợ 130 và sổ cái cân nhưng vẫn sai đối tác, vì vậy phải NO-GO. R2 chỉ được xem xét khi khóa, số lượng và tiền đúng, không trùng khoản mở, kiểm tra nghiệp vụ hoàn tất. Quyết định còn phải xét quyền production, kết nối, phục hồi và nhân sự trực. Khi thời gian tiếp tục không còn đáp ứng cửa sổ quay lui, phải hoãn và bắt đầu khôi phục trước mốc 22:45. Một quyết định đúng cần có bằng chứng, người ký, thời điểm hiệu lực và cách theo dõi sau khi mở hệ thống.

